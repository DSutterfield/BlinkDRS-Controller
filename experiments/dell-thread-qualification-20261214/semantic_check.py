"""Qualification reporting only; never relaxes production acceptance rules."""
import json,math,hashlib,dataclasses,importlib
def safe(value):
 if dataclasses.is_dataclass(value):
  kind=(type(value).__module__,type(value).__name__)
  issuers={('animal_review_routes','Certificate'):'ISSUER',('cat_path_runtime','Decision'):'ISSUER',('cat_fragment_alias','_Certificate'):'_ISSUER'}
  if kind not in issuers:raise TypeError('Unsupported private capability report type')
  if value.issuer is not getattr(importlib.import_module(kind[0]),issuers[kind]):raise ValueError('Invalid private capability issuer')
  return dict(native_capability_type='.'.join(kind),fields={f.name:safe(getattr(value,f.name))for f in dataclasses.fields(value)if f.name!='issuer'})
 if isinstance(value,bytes):return {'bytes_sha256':hashlib.sha256(value).hexdigest(),'bytes':len(value)}
 if isinstance(value,(list,tuple)):return [safe(v)for v in value]
 if isinstance(value,dict):return {str(k):safe(v)for k,v in value.items()}
 return value
def compare(a,b):
 count=0;maximum=0.;changed=[];categorical=[]
 def walk(x,y,path):
  nonlocal count,maximum
  if isinstance(x,str)and isinstance(y,str):
   try:xx=json.loads(x);yy=json.loads(y)
   except(ValueError,TypeError):pass
   else:
    if isinstance(xx,(dict,list))and type(xx)is type(yy):walk(xx,yy,path+'(json)');return
  if type(x)is not type(y):categorical.append(path+':type');return
  if isinstance(x,dict):
   if x.keys()!=y.keys():categorical.append(path+':keys');return
   for key in x:walk(x[key],y[key],path+'/'+str(key))
  elif isinstance(x,list):
   if len(x)!=len(y):categorical.append(path+':count');return
   for i,(left,right)in enumerate(zip(x,y)):walk(left,right,path+'/'+str(i))
  elif isinstance(x,float):
   if not(math.isfinite(x)and math.isfinite(y)):categorical.append(path+':nonfinite')
   elif x!=y:
    count+=1;maximum=max(maximum,abs(x-y))
    if len(changed)<20:changed.append(path)
  elif x!=y:categorical.append(path+':value')
 walk(a,b,'')
 return dict(nonfloating_values_and_order_exact=not categorical,numeric_difference_count=count,maximum_absolute_numeric_difference=maximum,numeric_path_examples=changed,categorical_difference_count=len(categorical),categorical_path_examples=categorical[:30])
