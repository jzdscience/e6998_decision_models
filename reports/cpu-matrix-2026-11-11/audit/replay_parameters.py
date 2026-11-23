"""Independent saved-parameter replay: stdlib + NumPy/SciPy only, no gold/model fits.

Requires an explicitly accepted freeze hash. Opens only frozen run artifacts under
prepared/preflight/features/fit, never the external ZIP, evaluation or sealed gold.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time
import numpy as np
import scipy.sparse as sp

TASK_DATA={'squad':['squad1','squad2'],'anli':['anli']}
LABELS={'squad':['answerable','unanswerable'],'anli':['entailment','neutral','contradiction']}
RECIPES=['tfidf400','tfidf1600','minilm400','minilm1600']
COUNTS={'squad1':2000,'squad2':4000,'anli':3200}

class ReplayError(RuntimeError): pass

def need(condition,message):
    if not condition:raise ReplayError(message)

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def fp(x):return digest(canonical(x))
def textkey(s):return digest(s.encode('utf-8'))

def check_seal(value,key):
    need(value.get(key)==fp({k:v for k,v in value.items() if k!=key}),f'Seal mismatch: {key}')
    return value

def safe(root,name):
    rel=Path(name);need(not rel.is_absolute() and '..' not in rel.parts,'Unsafe artifact name')
    current=root
    for part in rel.parts:
        current=current/part;need(not current.is_symlink(),'Symlink artifact: '+name)
    need(current.is_file(),'Missing artifact: '+name)
    return current

def jread(path):return json.loads(path.read_bytes())
def rows(path):return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]
def array(path):return np.load(path,allow_pickle=False)

def normalize_dense(x):
    x=np.asarray(x,dtype=np.float64);n=np.sqrt(np.sum(x*x,axis=1))
    need(np.isfinite(x).all() and (n>0).all(),'Invalid dense descriptor')
    return x/n[:,None]

def pair(a,b):
    if sp.issparse(a):
        a=sp.csr_matrix(a,dtype=np.float64);b=sp.csr_matrix(b,dtype=np.float64)
        delta=(a-b).tocsr();delta.data=np.abs(delta.data)
        x=sp.hstack((a,b,delta,a.multiply(b)),format='csr')
        x.sum_duplicates();x.eliminate_zeros();x.sort_indices()
        n=np.sqrt(np.asarray(x.multiply(x).sum(axis=1)).ravel())
        inv=np.divide(1.,n,out=np.zeros_like(n),where=n>0)
        return (sp.diags(inv,format='csr')@x).tocsr()
    a=np.asarray(a,dtype=np.float64);b=np.asarray(b,dtype=np.float64)
    return normalize_dense(np.concatenate((a,b,np.abs(a-b),a*b),axis=1))

def probabilities(x,coef,intercept,classes,label_order):
    need(len(set(classes))==len(classes) and set(classes)==set(label_order),'Class mapping mismatch')
    need(coef.dtype==np.float64 and intercept.dtype==np.float64 and np.isfinite(coef).all() and np.isfinite(intercept).all(),'Invalid fitted arrays')
    z=np.asarray(x@coef.T,dtype=np.float64)+intercept
    if len(classes)==2:
        need(coef.shape==(1,x.shape[1]) and intercept.shape==(1,),'Wrong binary coefficient shape')
        # Independent stable sigmoid, no scipy.special or implementation replay function.
        z=z[:,0];positive=np.empty_like(z);nonnegative=z>=0
        positive[nonnegative]=1./(1.+np.exp(-z[nonnegative]))
        ez=np.exp(z[~nonnegative]);positive[~nonnegative]=ez/(1.+ez)
        out=np.column_stack((1.-positive,positive))
    else:
        need(coef.shape==(len(classes),x.shape[1]) and intercept.shape==(len(classes),),'Wrong multiclass coefficient shape')
        z=z-np.max(z,axis=1,keepdims=True);ex=np.exp(z);out=ex/np.sum(ex,axis=1,keepdims=True)
    out=out[:,[classes.index(label) for label in label_order]]
    need(np.isfinite(out).all() and ((out>=0)&(out<=1)).all() and np.allclose(out.sum(axis=1),1,rtol=0,atol=1e-12),'Invalid replayed probabilities')
    return out

def grams(text):
    ts=re.findall(r'(?u)\b\w\w+\b',text.lower())
    return ts+[' '.join(ts[i:i+2]) for i in range(len(ts)-1)]

def rebuild_vocabulary(train):
    counts=Counter();documents=[r['field_a'] for r in train]+[r['field_b'] for r in train]
    for text in documents:counts.update(set(grams(text)))
    terms=sorted(counts)
    idf=np.array([math.log((1+len(documents))/(1+counts[t]))+1. for t in terms],dtype=np.float64)
    return terms,idf,len(documents)

def rebuild_fields(texts,terms,idf):
    positions={t:i for i,t in enumerate(terms)};values=[];indices=[];indptr=[0]
    for text in texts:
        counts=Counter(g for g in grams(text) if g in positions)
        cols=sorted(positions[g] for g in counts)
        val=np.array([counts[terms[c]]*idf[c] for c in cols],dtype=np.float64)
        if len(val):val/=np.sqrt(np.sum(val*val))
        values.extend(val);indices.extend(cols);indptr.append(len(values))
    return sp.csr_matrix((np.asarray(values,dtype=np.float64),np.asarray(indices,dtype=np.int32),np.asarray(indptr,dtype=np.int64)),shape=(len(texts),len(terms)))

def get_texts(groups):
    found={}
    for group in groups:
        for r in group:
            for side in ['field_a','field_b']:
                text=r[side];key=textkey(text)
                need(found.setdefault(key,text)==text,'Text hash collision')
    return found

def design(rr,lookup,source):
    ai=[lookup[textkey(r['field_a'])] for r in rr];bi=[lookup[textkey(r['field_b'])] for r in rr]
    return pair(source[ai],source[bi])

def compare_predictions(stored,expected_ids,prob,label_order,tag,tolerance):
    need([r.get('sample_id') for r in stored]==expected_ids,tag+': prediction ID/order mismatch')
    need(all(set(r)=={'sample_id','probabilities','predicted_label'} for r in stored),tag+': prediction schema')
    saved=np.asarray([r['probabilities'] for r in stored],dtype=np.float64)
    need(saved.shape==prob.shape and np.isfinite(saved).all(),tag+': invalid stored probabilities')
    delta=float(np.max(np.abs(saved-prob)))
    need(delta<=tolerance,tag+': probabilities differ by '+str(delta))
    labels=[label_order[int(i)] for i in np.argmax(prob,axis=1)]
    need(labels==[r['predicted_label'] for r in stored],tag+': replayed labels differ')
    need([label_order[int(i)] for i in np.argmax(saved,axis=1)]==labels,tag+': stored argmax labels differ')
    return delta

def run(run_dir,expected_freeze_hash,expected_freeze_sha256,output_file):
    started=time.perf_counter();run_dir=Path(run_dir).resolve();output_file=Path(output_file).resolve()
    need(not output_file.is_relative_to(run_dir),'Audit output must be outside immutable run')
    need(not output_file.exists(),'Audit output already exists')
    freeze_file=safe(run_dir,'freeze.json');freeze_bytes=freeze_file.read_bytes();freeze=check_seal(json.loads(freeze_bytes),'freeze_hash')
    need(freeze['freeze_hash']==expected_freeze_hash,'Freeze not explicitly approved')
    if expected_freeze_sha256:need(digest(freeze_bytes)==expected_freeze_sha256,'Freeze file SHA mismatch')
    need(freeze['status']=='FROZEN' and freeze['total_predictions']==36800,'Wrong freeze scope')
    artifacts=freeze['artifacts']
    need(all(Path(name).parts[0] in ['prepared','preflight','features','fit'] for name in artifacts),'Unexpected frozen artifact scope')
    for name,h in artifacts.items():need(digest(safe(run_dir,name).read_bytes())==h,'Frozen artifact changed: '+name)
    actual={str(p.relative_to(run_dir)) for stage in ['prepared','preflight','features','fit'] for p in (run_dir/stage).rglob('*') if p.is_file() or p.is_symlink()}
    need(actual==set(artifacts),'Frozen file inventory mismatch')
    manifests={stage:check_seal(jread(safe(run_dir,stage+'/manifest.json')),'manifest_hash') for stage in ['prepared','preflight','features','fit']}
    for stage,m in manifests.items():need(m['manifest_hash']==freeze['manifest_hashes'][stage],stage+': manifest hash mismatch')
    protocol=jread(safe(run_dir,'prepared/protocol.json'))
    need(digest(safe(run_dir,'prepared/protocol.json').read_bytes())==freeze['protocol_identity']['sha256'],'Protocol bytes mismatch')
    need(protocol['pair_descriptor']['formula']=='L2([u, v, abs(u - v), u * v])','Unexpected pair formula')
    expected_tfidf={'analyzer':'word','ngram_range':[1,2],'lowercase':True,'strip_accents':None,'token_pattern':r'(?u)\b\w\w+\b','stop_words':None,'min_df':1,'max_df':1.0,'max_features':None,'binary':False,'norm':'l2','use_idf':True,'smooth_idf':True,'sublinear_tf':False}
    need(protocol['tfidf']['options']==expected_tfidf,'Unexpected TF-IDF options')
    training={task:rows(safe(run_dir,'prepared/training-'+task+'.jsonl')) for task in TASK_DATA}
    evaluation={ds:rows(safe(run_dir,'prepared/evaluation-'+ds+'.jsonl')) for ds in COUNTS}
    for task,rr in training.items():
        need(len(rr)==1600 and len({r['sample_id'] for r in rr})==1600,task+': training membership')
        for budget in [400,1600]:
            selected=[r for r in rr if budget in r['budgets']]
            need(len(selected)==budget and fp(sorted(r['sample_id'] for r in selected))==protocol['selection']['expected_ids_fingerprints'][task][str(budget)],task+': selected-ID fingerprint')
    for ds,rr in evaluation.items():
        need(len(rr)==COUNTS[ds] and all('label' not in r and 'gold' not in r for r in rr),ds+': evaluation scope/labels')
        need(fp(sorted(r['sample_id'] for r in rr))==protocol['evaluation_sets'][ds]['ids_fingerprint'],ds+': evaluation IDs')
    all_texts=get_texts([*training.values(),*evaluation.values()]);keys=sorted(all_texts)
    field_meta=rows(safe(run_dir,'features/texts.jsonl'));need([r['text_sha256'] for r in field_meta]==keys,'MiniLM field alignment')
    embedded=array(safe(run_dir,'features/minilm-fields.npy'));need(embedded.dtype==np.float32 and embedded.shape==(len(keys),384) and np.isfinite(embedded).all(),'MiniLM array identity')
    need(np.allclose(np.linalg.norm(embedded,axis=1),1,rtol=0,atol=2e-5),'MiniLM unit norms')
    dense_lookup={k:i for i,k in enumerate(keys)}
    fits={};cells={};total=0
    for task,datasets in TASK_DATA.items():
        label_order=LABELS[task]
        for recipe in RECIPES:
            fit=task+'-'+recipe;directory=run_dir/'fit'/fit;summary=jread(safe(run_dir,'fit/'+fit+'/model.json'))
            budget=int(recipe.removeprefix('tfidf').removeprefix('minilm'));train=[r for r in training[task] if budget in r['budgets']]
            need(summary['training']['count']==budget and summary['training']['ordered_ids_fingerprint']==fp([r['sample_id'] for r in train]),fit+': training order')
            need(summary['label_order']==label_order and summary['classifier']==protocol['classifier'],fit+': model configuration')
            for name,h in summary['files'].items():need(digest(safe(run_dir,'fit/'+fit+'/'+name).read_bytes())==h,fit+': fitted artifact hash '+name)
            coef=array(directory/'coef.npy');intercept=array(directory/'intercept.npy')
            feature_delta=None;idf_delta=None;terms_count=None
            if recipe.startswith('tfidf'):
                terms,idf,documents=rebuild_vocabulary(train)
                need(terms==jread(directory/'vocabulary.json'),fit+': vocabulary is not selected-training-only')
                saved_idf=array(directory/'idf.npy');need(saved_idf.shape==idf.shape,fit+': IDF shape')
                idf_delta=float(np.max(np.abs(saved_idf-idf)));need(idf_delta<=1e-14,fit+': IDF differs from selected training document frequencies')
                need(summary['features']['fit_documents']==documents==2*budget,fit+': wrong vocabulary document budget')
                needed=get_texts([train,*[evaluation[d] for d in datasets]]);ordered=sorted(needed)
                need(jread(directory/'fields-index.json')==ordered,fit+': TF-IDF field ordering')
                shape=tuple(summary['features']['fields_shape'])
                need(shape==(len(ordered),len(terms)),fit+': TF-IDF field shape')
                parts={name:array(directory/('fields.'+name+'.npy')) for name in ['data','indices','indptr']}
                saved=sp.csr_matrix((parts['data'],parts['indices'],parts['indptr']),shape=shape);saved.check_format(full_check=True)
                need(saved.dtype==np.float64 and np.isfinite(saved.data).all(),fit+': TF-IDF data type')
                independent=rebuild_fields([needed[k] for k in ordered],terms,idf)
                diff=saved-independent;feature_delta=float(np.max(np.abs(diff.data))) if diff.nnz else 0.
                need(feature_delta<=1e-12,fit+': cached TF-IDF vectors differ from independently transformed text')
                source=independent;lookup={k:i for i,k in enumerate(ordered)};terms_count=len(terms)
            else:source=embedded;lookup=dense_lookup
            for ds in datasets:
                rr=evaluation[ds];x=design(rr,lookup,source);need(x.shape[1]==summary['descriptor']['width'],fit+': descriptor width')
                prob=probabilities(x,coef,intercept,summary['classes'],label_order)
                stored=rows(directory/('predictions-'+ds+'.jsonl'))
                delta=compare_predictions(stored,[r['sample_id'] for r in rr],prob,label_order,fit+'/'+ds,1e-12)
                cells[recipe+'-'+ds]={'fit':fit,'n':len(stored),'probabilities_replayed':True,'labels_exact':True,'max_absolute_probability_difference':delta}
                total+=len(stored)
            fits[fit]={'budget':budget,'classes':summary['classes'],'coefficient_shape':list(coef.shape),'intercept_shape':list(intercept.shape),'training_ids_verified':True,'training_only_vocabulary_size':terms_count,'idf_max_absolute_difference':idf_delta,'cached_tfidf_max_absolute_difference':feature_delta,'source_feature_rows':int(source.shape[0])}
    need(total==36800 and len(cells)==12 and len(fits)==8,'Missing fit or prediction cell')
    for name,h in artifacts.items():need(digest(safe(run_dir,name).read_bytes())==h,'Artifact changed during replay: '+name)
    need(freeze_file.read_bytes()==freeze_bytes,'Freeze changed during replay')
    result={'status':'PASS_INDEPENDENT_PARAMETER_REPLAY','reviewed_at_utc':datetime.now(timezone.utc).isoformat(),'run_directory':str(run_dir),'freeze_hash':expected_freeze_hash,'freeze_file_sha256':digest(freeze_bytes),'scope':'No project/sklearn imports, no classifier fitting, no gold or evaluation.json access. Frozen artifact identities and text-to-feature/parameter-to-probability replay only.','script_sha256':digest(Path(__file__).read_bytes()),'frozen_artifacts_verified':len(artifacts),'fits':fits,'cells':cells,'total_predictions_replayed':total,'max_absolute_probability_difference':max(c['max_absolute_probability_difference'] for c in cells.values()),'elapsed_seconds':time.perf_counter()-started}
    output_file.parent.mkdir(parents=True,exist_ok=True);output_file.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ['fits','cells']},indent=2))

def self_test(output_file):
    # No dataset files, classifiers, or model weights involved.
    a=np.array([[1.,0.],[0.,1.]]);b=np.array([[0.,1.],[1.,0.]])
    dense=pair(a,b);sparse=pair(sp.csr_matrix(a),sp.csr_matrix(b))
    need(np.max(np.abs(dense-sparse.toarray()))<1e-15,'Dense/sparse authored pair disagreement')
    zero=pair(sp.csr_matrix((1,2)),sp.csr_matrix((1,2)));need(zero.nnz==0,'Zero row mishandled')
    z=np.array([[-1000.],[0.],[1000.]])
    binary=probabilities(z,np.array([[1.]]),np.array([0.]),['a','b'],['b','a'])
    need(np.array_equal(binary,np.array([[0.,1.],[.5,.5],[1.,0.]])),'Binary stable sigmoid/class order')
    multi=probabilities(np.array([[1.,2.]]),np.array([[1.,0.],[0.,1.],[-1.,0.]]),np.zeros(3),['a','b','c'],['c','a','b'])
    expected=np.exp(np.array([-1.,1.,2.])-2);expected/=expected.sum();need(np.max(np.abs(multi[0]-expected))<1e-15,'Multiclass class order')
    rr=[{'field_a':'red blue red','field_b':'green blue'},{'field_a':'blue sky','field_b':'red sky'}]
    terms,idf,n=rebuild_vocabulary(rr);need(n==4 and 'red blue' in terms,'Vocabulary fixture')
    x=rebuild_fields(['notinvocabulary','red red blue'],terms,idf);need(x[0].nnz==0 and x[1].nnz>0,'OOV fixture')
    good=[{'sample_id':'one','probabilities':[.5,.5],'predicted_label':'a'}]
    compare_predictions(good,['one'],np.array([[.5,.5]]),['a','b'],'self',1e-12)
    caught=[]
    for name,mutant in [('probability',[{'sample_id':'one','probabilities':[.51,.49],'predicted_label':'a'}]),('argmax',[{'sample_id':'one','probabilities':[.5,.5],'predicted_label':'b'}])]:
        try:compare_predictions(mutant,['one'],np.array([[.5,.5]]),['a','b'],'self',1e-12)
        except ReplayError as exc:caught.append({'case':name,'failure':str(exc)})
        else:raise ReplayError('Negative control was not detected')
    result={'status':'PASS_AUTHORED_HELPER_SELF_TEST','negative_controls':caught,'script_sha256':digest(Path(__file__).read_bytes())}
    output_file=Path(output_file);need(not output_file.exists(),'Selftest output exists');output_file.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-dir',type=Path);parser.add_argument('--expected-freeze-hash');parser.add_argument('--expected-freeze-sha256');parser.add_argument('--output',required=True,type=Path);parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    if args.self_test:self_test(args.output)
    else:
        if not args.run_dir or not args.expected_freeze_hash:parser.error('--run-dir and --expected-freeze-hash are required')
        run(args.run_dir,args.expected_freeze_hash,args.expected_freeze_sha256,args.output)
