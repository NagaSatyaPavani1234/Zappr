import numpy as np, pandas as pd, datetime as dt, sys
rng=np.random.default_rng(42); N=3000
TODAY=dt.date(2026,12,14)
BIZ={'Boutique':['Clothing','Sarees'],'Cosmetics':['Cosmetics','Skincare'],'Electronics':['Mobile','Electronics'],
     'Furniture':['Furniture'],'Jewellery':['Jewellery'],'Salon':['Services'],'Footwear':['Footwear']}
BIZ_P={'Boutique':.22,'Cosmetics':.15,'Electronics':.17,'Furniture':.12,'Jewellery':.13,'Salon':.11,'Footwear':.10}
# (min, max, lognormal median) in INR
PRICE={'Clothing':(399,7999,1800),'Sarees':(799,24999,4500),'Cosmetics':(149,4999,800),'Skincare':(199,5999,950),
       'Mobile':(6999,69999,17999),'Electronics':(999,79999,9999),'Furniture':(2999,89999,18000),
       'Jewellery':(999,149999,12000),'Services':(199,9999,1200),'Footwear':(299,6999,1499)}
SIZED={'Clothing','Sarees','Footwear','Jewellery'}
SRC=['WhatsApp','Instagram','Walk-in','Phone','Website','Referral']; SRC_P=[.30,.22,.18,.11,.11,.08]
SRC_EFF={'WhatsApp':.15,'Instagram':-.35,'Walk-in':.45,'Phone':.05,'Website':-.2,'Referral':.4}
CITY=['Hyderabad','Vijayawada','Visakhapatnam','Guntur','Warangal','Tirupati','Nellore','Kakinada','Rajahmundry','Karimnagar']
CITY_P=[.28,.14,.13,.09,.08,.07,.06,.05,.05,.05]
FIRST_M=['Ravi','Suresh','Ramesh','Kiran','Srinivas','Venkatesh','Naveen','Praveen','Mahesh','Rajesh','Sai','Harsha','Vamsi','Karthik','Anil','Prasad','Chaitanya','Teja','Arjun','Rahul','Vikram','Imran','Abdul','Joseph','Aditya','Rohit','Manoj','Gopal','Siva','Nikhil']
FIRST_F=['Lakshmi','Swathi','Divya','Sravani','Pavani','Bhavana','Keerthi','Anusha','Sowmya','Haritha','Priya','Sneha','Madhuri','Ramya','Deepika','Sirisha','Kavya','Meghana','Ayesha','Fathima','Mary','Neha','Pooja','Anjali','Revathi','Sushma','Tejaswini','Harika','Mounika','Sindhu']
LAST=['Reddy','Rao','Naidu','Chowdary','Varma','Sharma','Gupta','Goud','Yadav','Kumar','Raju','Babu','Setty','Patel','Iyer','Nair','Das','Prasad','Kondapalli','Gaddam','Bandi','Pulla','Mekala']
MUS={'Imran','Abdul','Ayesha','Fathima'}
CHR={'Joseph','Mary'}
def r100(x): return int(max(100,round(x/100)*100))
rows=[]
for i in range(N):
    biz=rng.choice(list(BIZ_P),p=list(BIZ_P.values())); cat=rng.choice(BIZ[biz])
    lo,hi,med=PRICE[cat]; price=int(np.clip(rng.lognormal(np.log(med),.6),lo,hi))
    price=price//100*100+99 if price>500 else price//10*10+9
    src=rng.choice(SRC,p=SRC_P); city=rng.choice(CITY,p=CITY_P)
    lang=rng.choice(['Telugu','English','Hindi'],p=[.55,.30,.15] if city!='Hyderabad' else [.40,.38,.22])
    fem=rng.random()<.55
    fn=rng.choice(FIRST_F if fem else FIRST_M)
    if fn in MUS: ln=rng.choice(['Mohammed','Syed','Begum' if fem else 'Ahmed'])
    elif fn in CHR: ln=rng.choice(['Joseph','Thomas','Paul','Raju','Babu'])
    else: ln=rng.choice(LAST)
    name=f"{fn} {ln}"
    interest=rng.choice(['High','Medium','Low'],p=[.32,.42,.26])
    ib={'High':.15,'Medium':0,'Low':-.15}[interest]
    budget=r100(price*rng.lognormal(ib-.02,.32))
    ratio=budget/price
    disc=bool(rng.random()<(.75 if ratio<.9 else .4))
    avail=bool(rng.random()<.86)
    deliv=bool(rng.random()<({'Furniture':.92,'Electronics':.6,'Mobile':.45,'Services':0.0}.get(cat,.55)))
    if src=='Walk-in': deliv=deliv and rng.random()<.4
    ddays=int(np.clip(rng.gamma(2.2,1.7 if cat!='Furniture' else 3.2),1,21)) if deliv else 0
    prev=int(min(10,rng.poisson(1.1 if src in('Walk-in','Referral','WhatsApp') else .6)))
    resp=round(float(np.clip(rng.lognormal(np.log(5 if src in('Walk-in','Phone') else 9),1.0),.1,96)),1)
    if src=='Walk-in': resp=round(min(resp,2.0),1)
    inter=int(np.clip(rng.poisson({'High':5,'Medium':3.5,'Low':2}[interest]),1,12))
    days=int(min(120,rng.exponential(30))); edate=TODAY-dt.timedelta(days=days+1)
    fu_done=bool(rng.random()<(.7 if biz in('Furniture','Electronics','Jewellery') else .55))
    fu_cnt=int(np.clip(rng.poisson(1.8)+1,1,6)) if fu_done else 0
    fu_cnt=min(fu_cnt,days+1) if fu_done else 0
    last_fu=int(rng.integers(0,days+1)) if fu_done else None
    # ---- purchase logit (pre-decision features only) ----
    z=0.35
    z+=1.9*np.clip(np.log(ratio),-1.2,.4)
    z+={'High':.9,'Medium':0,'Low':-.9}[interest]
    z+=-1.6 if not avail else 0
    z+=-.08*max(0,ddays-3)
    z+=.22*min(prev,4)
    z+=-.022*min(resp,72)
    z+=.10*(inter-3)
    z+=.28*min(fu_cnt,3)-(.35 if not fu_done and resp>24 else 0)
    z+=-.25 if disc else 0
    z+=SRC_EFF[src]
    z+=-.15*np.log1p(price/5000)
    z+=rng.normal(0,.75)
    bought=rng.random()<1/(1+np.exp(-z))
    rows.append(dict(lead_id=f"ZP{i+1:05d}",customer_name=name,city=city,preferred_language=lang,
        enquiry_date=edate.isoformat(),days_since_enquiry=days+1,business_type=biz,enquiry_source=src,
        product_category=cat,product_price=price,customer_budget=budget,customer_interest=interest,
        discount_requested=disc,product_available=avail,delivery_required=deliv,delivery_days=ddays,
        previous_orders=prev,response_time_hours=resp,customer_interactions=inter,
        follow_up_done=fu_done,follow_up_count=fu_cnt,last_follow_up_days=last_fu,
        purchase_status='Yes' if bought else 'No',ratio_tmp=ratio,sized_tmp=cat in SIZED))
d=pd.DataFrame(rows)
# ---- reason not purchased ----
REASONS=['High price','Size unavailable','Product unavailable','Delivery concern','Needs more info','Missed follow-up','Not interested']
ACTION={'High price':'Offer discount / EMI option','Size unavailable':'Notify when size is back in stock',
 'Product unavailable':'Suggest similar product','Delivery concern':'Offer faster or free delivery',
 'Needs more info':'Send product details, photos & reviews','Missed follow-up':'Send personalised follow-up now',
 'Not interested':'Add to festive offer list (low priority)'}
REC_P={'High price':.38,'Size unavailable':.42,'Product unavailable':.33,'Delivery concern':.40,'Needs more info':.45,'Missed follow-up':.48,'Not interested':.07}
reason=[];action=[];rec=[]
for r in d.itertuples():
    if r.purchase_status=='Yes': reason.append('');action.append('');rec.append('');continue
    w=np.array([
        3.5*max(0,1.05-r.ratio_tmp)+(1.0 if r.discount_requested else .1),
        (1.4 if r.sized_tmp and r.product_available else 0),
        (4.0 if not r.product_available else 0),
        (.25*max(0,r.delivery_days-4) if r.delivery_required else 0)+.05,
        (.9 if r.enquiry_source in('Website','Instagram') else .3)+(.5 if r.customer_interactions<=2 else 0),
        (1.6 if not r.follow_up_done else .1)+(.8 if r.response_time_hours>24 else 0),
        {'High':.05,'Medium':.4,'Low':1.6}[r.customer_interest]])
    k=REASONS[rng.choice(7,p=w/w.sum())]
    p=REC_P[k]*{'High':1.35,'Medium':1.0,'Low':.6}[r.customer_interest]*(.6 if r.days_since_enquiry>60 else 1)*(1+.08*min(r.previous_orders,3))
    reason.append(k);action.append(ACTION[k]);rec.append('Yes' if rng.random()<min(p,.85) else 'No')
d['reason_not_purchased']=reason;d['recovery_action']=action;d['recovered']=rec
d=d.drop(columns=['ratio_tmp','sized_tmp'])
d['last_follow_up_days']=d['last_follow_up_days'].astype('Int64')
d.to_csv(sys.argv[1],index=False)
