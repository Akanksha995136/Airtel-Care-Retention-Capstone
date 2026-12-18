SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},
    "plan_id": {"type": "str", "required": True, "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]},
    "contract": {"type": "str", "required": True, "allowed": ["month-to-month", "one-year", "two-year"]},
    "tenure_months": {"type": "int", "required": True, "min": 1, "max": 72},
    "monthly_charges_inr": {"type": "float", "required": True, "min": 1, "max": 3000},
    "support_calls_30d": {"type": "int", "required": True, "min": 0, "max": 20},
    "autopay": {"type": "str", "required": True, "allowed": ["Yes", "No"]},
}

def missing(x):
 return str(x).strip() in ('','NA','null','None')

def convert(x,kind):
 try: return kind(x)
 except (TypeError,ValueError,OverflowError):return None

def safe_int(x):return convert(x,int)
def safe_float(x):return convert(x,float)

def validate_record(record,schema):
 errors=[]
 for field,s in schema.items():
  x=record.get(field)
  if missing(x):
   if s.get('required'):errors.append((field,'required'))
   continue
  v=dict(int=safe_int,float=safe_float,str=str)[s['type']](x)
  if v is None:errors.append((field,'type'));continue
  if 'min' in s and v<s['min']:errors.append((field,'min'))
  if 'max' in s and v>s['max']:errors.append((field,'max'))
  if 'allowed' in s and v not in s['allowed']:errors.append((field,'allowed'))
 return errors
