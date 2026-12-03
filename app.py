import os
from pathlib import Path
from datetime import date
import pandas as pd
import plotly.express as px
import streamlit as st
from finance import REQUIRED, MAX_AMOUNT, validate, summary, budget, savings_plan, guidance, for_month, spending_by_category
from agent import ask_agent
from business_ui import render_business

st.set_page_config(page_title='فلوسي AI',page_icon='💰',layout='wide')
st.markdown('''<style>
.block-container {direction:rtl; text-align:right; max-width:1200px; padding-top:2rem;}
h1,h2,h3,p,[data-testid="stMetricLabel"] {direction:rtl;text-align:right;}
[data-testid="stSidebar"] {direction:rtl;}
[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.25);border-radius:16px;padding:14px;min-width:0;}
[data-testid="stMetricValue"] {font-size:clamp(1.15rem, 2.5vw, 1.9rem)!important;white-space:normal!important;overflow-wrap:anywhere!important;line-height:1.3;}
[data-testid="stMetricValue"] div {white-space:normal!important;overflow-wrap:anywhere!important;overflow:visible!important;text-overflow:clip!important;}
@media(max-width:640px){.block-container{padding:1rem;}.stTabs [data-baseweb="tab-list"]{overflow-x:auto;}}
</style>''',unsafe_allow_html=True)
st.title('💰 فلوسي AI 2.0 | Flosi AI')
st.caption('مشروع أحمد طه | جامعة قطر | تخصص المالية')
st.info('نموذج تعليمي ببيانات افتراضية وبالريال القطري. لا تُدخل معلومات بنكية أو بيانات شخصية حساسة.')
mode=st.radio('اختر نوع الإدارة المالية',['👤 المالية الشخصية','🏪 المشاريع الصغيرة'],horizontal=True,key='flosi_mode')
if mode=='🏪 المشاريع الصغيرة':
    render_business()
    st.caption('لأغراض تعليمية فقط؛ لا يقدم توصيات استثمارية شخصية.')
    st.stop()
base=Path(__file__).parent

def sample():
    return validate(pd.read_csv(base/'Flosi_AI_Clean_Data.csv',encoding='utf-8-sig'))

def replace_data(new):
    st.session_state.df=new
    st.session_state.flosi_chat=[]
    st.session_state.pending_month=max(new['التاريخ'].str[:7], default=date.today().strftime('%Y-%m'))

if 'df' not in st.session_state: replace_data(sample())
if 'flosi_chat' not in st.session_state: st.session_state.flosi_chat=[]
with st.sidebar:
    st.header('إدارة البيانات')
    uploaded=st.file_uploader('استيراد بيانات CSV',type=['csv'])
    if st.button('اعتماد الملف واستبدال البيانات',disabled=uploaded is None):
        try:
            if uploaded.size>5_000_000: raise ValueError('حجم الملف يتجاوز 5 ميغابايت')
            uploaded.seek(0)
            incoming=validate(pd.read_csv(uploaded,encoding='utf-8-sig'))
            replace_data(incoming)
            st.session_state.notice='تم استيراد البيانات بنجاح'
            st.rerun()
        except (ValueError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as e:
            st.error(f'لم يتم استبدال البيانات: {e}')
    if st.button('إعادة تعيين البيانات التجريبية'):
        replace_data(sample()); st.rerun()
    clear=st.checkbox('أؤكد مسح جميع العمليات والمحادثة')
    if st.button('مسح البيانات',disabled=not clear):
        replace_data(pd.DataFrame(columns=REQUIRED)); st.rerun()
    st.caption('البيانات والتعديلات ضمن الجلسة الحالية؛ صدّر CSV للاحتفاظ بها.')
if 'notice' in st.session_state: st.success(st.session_state.pop('notice'))
all_df=validate(st.session_state.df)
months=sorted(set(all_df['التاريخ'].str[:7]) | {date.today().strftime('%Y-%m')},reverse=True)
if 'pending_month' in st.session_state: st.session_state.month=st.session_state.pop('pending_month')
if st.session_state.get('month') not in months: st.session_state.month=months[0]
month=st.selectbox('الشهر المالي (سنة-شهر)',months,key='month')
if st.session_state.get('chat_month')!=month:
    st.session_state.flosi_chat=[]; st.session_state.chat_month=month

df=for_month(all_df,month); s=summary(df)
fmt=lambda n:f'{n:,.2f} ر.ق'
tabs=st.tabs(['📊 لوحة التحكم','➕ إضافة عملية','📋 الميزانية','🎯 الادخار','💬 المساعد المالي','📁 البيانات'])
with tabs[0]:
    st.subheader('نظرة عامة على الشهر')
    a,b=st.columns(2); a.metric('إجمالي الدخل',fmt(s['income'])); b.metric('إجمالي المصروفات',fmt(s['expense']))
    c,d=st.columns(2); c.metric('الرصيد المتبقي',fmt(s['balance'])); d.metric('نسبة الفائض',f"{s['saving_rate']}%" if s['income'] else 'غير متاحة')
    if s['balance']<0: st.warning('المصروفات أعلى من الدخل لهذا الشهر.')
    costs=spending_by_category(df).rename('المبلغ (ر.ق)').reset_index()
    if costs.empty: st.info('لا توجد مصروفات في الشهر المحدد.')
    else:
        pie=px.pie(costs,names='الفئة',values='المبلغ (ر.ق)',title='توزيع المصروفات',hole=.45)
        bar=px.bar(costs.sort_values('المبلغ (ر.ق)'),x='المبلغ (ر.ق)',y='الفئة',orientation='h',title='المصروفات حسب الفئة')
        for chart in [pie,bar]:
            chart.update_layout(font=dict(family='Tahoma, Arial'),margin=dict(l=20,r=20,t=65,b=30))
            st.plotly_chart(chart,use_container_width=True)
with tabs[1]:
    st.subheader('إضافة عملية مالية')
    with st.form('new_entry'):
        dt=st.date_input('التاريخ',date.today())
        kind=st.selectbox('نوع العملية',['مصروف','دخل'])
        category=st.selectbox('الفئة',['طعام','مواصلات','دراسة','ترفيه','تسوق','اتصالات','مكافأة جامعية','عمل جزئي','أخرى'])
        amount=st.number_input('المبلغ بالريال القطري',min_value=0.01,max_value=float(MAX_AMOUNT),step=1.0,format='%.2f')
        note=st.text_input('الوصف (اختياري)',max_chars=200)
        submitted=st.form_submit_button('إضافة العملية')
    if submitted:
        try:
            entry=pd.DataFrame([[dt.isoformat(),kind,category,amount,note]],columns=REQUIRED)
            st.session_state.df=validate(pd.concat([all_df,entry],ignore_index=True))
            st.session_state.pending_month=dt.strftime('%Y-%m')
            st.session_state.flosi_chat=[]
            st.session_state.notice='تمت إضافة العملية بنجاح'; st.rerun()
        except ValueError as e: st.error(str(e))
with tabs[2]:
    st.subheader('إدارة الميزانية الشهرية')
    limit=st.number_input('حدد ميزانيتك الشهرية (ر.ق)',min_value=0.0,max_value=float(MAX_AMOUNT),value=1500.0,step=100.0)
    b=budget(df,limit)
    st.metric('المتبقي من الميزانية',fmt(b['remaining']))
    if limit>0:
        st.progress(min(1.0,b['spent']/limit)); st.caption(f"المستخدم من الميزانية: {b['spent']/limit*100:,.1f}%")
    else: st.caption('حدد ميزانية أكبر من صفر لعرض نسبة الاستخدام.')
    if b['remaining']<0: st.warning(guidance(df,limit))
    else: st.info(guidance(df,limit))
with tabs[3]:
    st.subheader('خطة الادخار')
    goal=st.number_input('هدف الادخار (ر.ق)',min_value=0.0,max_value=float(MAX_AMOUNT),value=3000.0,step=100.0)
    saved=st.number_input('المدخر حالياً (ر.ق)',min_value=0.0,max_value=float(MAX_AMOUNT),value=0.0,step=100.0)
    duration=st.number_input('عدد الأشهر',min_value=1,max_value=600,value=6,step=1)
    monthly=savings_plan(goal,duration,saved)
    st.metric('المطلوب ادخاره شهرياً',fmt(monthly))
    st.caption('الحساب: المبلغ المتبقي لتحقيق الهدف ÷ عدد الأشهر.')
    if saved>=goal: st.success('الهدف محقق وفق المدخلات.')
    elif monthly>max(0,s['balance']): st.warning('المبلغ المطلوب يتجاوز الفائض الحالي. جرّب تمديد المدة أو خفض الهدف.')
    else: st.success('الهدف ممكن حسابياً إذا استمر الفائض الشهري الحالي.')
with tabs[4]:
    st.subheader('🤖 وكيل فلوسي AI الذكي')
    st.caption('يستخدم نموذج OpenAI وأدوات حسابية لقراءة ملخص الشهر المحدد. لا يعدّل السجلات تلقائياً.')
    api_key=os.getenv('OPENAI_API_KEY','')
    try: api_key=st.secrets.get('OPENAI_API_KEY',api_key)
    except Exception: pass
    if not api_key: st.warning('الوكيل غير مفعّل. أضف OPENAI_API_KEY في إعدادات Secrets على Streamlit Cloud. بقية الوظائف متاحة.')
    st.caption('تُرسل أسئلتك ونتائج الحسابات اللازمة إلى OpenAI عند استخدام الوكيل؛ استخدم بيانات افتراضية فقط.')
    if st.button('مسح المحادثة',key='clear_chat'):
        st.session_state.flosi_chat=[]; st.rerun()
    for message in st.session_state.flosi_chat:
        with st.chat_message(message['role']): st.text(message['content'])
    question=st.chat_input('مثلاً: كيف أوفر 500 ريال شهرياً؟',disabled=not bool(api_key))
    if question:
        previous=list(st.session_state.flosi_chat)
        st.session_state.flosi_chat.append({'role':'user','content':question})
        with st.chat_message('user'): st.text(question)
        with st.chat_message('assistant'):
            with st.spinner('أحلل البيانات...'):
                try: answer=ask_agent(question,df,api_key,previous)
                except Exception: answer='تعذّر الاتصال بالوكيل الآن. تحقق من إعدادات API والرصيد والاتصال، ثم حاول مرة أخرى.'
                st.write(answer)
        st.session_state.flosi_chat.append({'role':'assistant','content':answer})
with tabs[5]:
    st.subheader('السجلات المالية')
    st.caption(f'عمليات الشهر المحدد: {len(df)} | إجمالي العمليات: {len(all_df)}')
    st.dataframe(df,use_container_width=True,hide_index=True)
    st.download_button('تنزيل جميع البيانات الحالية CSV',all_df.to_csv(index=False).encode('utf-8-sig'),'Flosi_AI_Export.csv','text/csv')
st.caption('لأغراض تعليمية فقط؛ لا يقدم توصيات استثمارية شخصية.')
