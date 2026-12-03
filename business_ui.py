"""Separate business workspace; no personal transactions are accessed."""
import os
from datetime import date
import pandas as pd
import plotly.express as px
import streamlit as st
from finance import MAX_AMOUNT
from business import (MONTH_FIELDS, SCENARIO_FIELDS, DEMO_MONTH, DEMO_SCENARIO, validate_month, validate_scenario, snapshot)
from agent import ask_business_agent

FMT=lambda n:f'{n:,.2f} ر.ق'


def render_business():
    st.header('🏪 إدارة المشاريع الصغيرة')
    st.caption('مساحة مستقلة عن مصروفاتك الشخصية، للطلاب أصحاب المشاريع الصغيرة. الأرقام بالريال القطري.')
    state=st.session_state
    if 'biz_records' not in state: state.biz_records={}
    if 'biz_scenarios' not in state: state.biz_scenarios={}
    if 'biz_chats' not in state: state.biz_chats={}
    project=st.text_input('اسم المشروع أو رمز تعليمي (اختياري)',value='مشروعي',max_chars=60,key='biz_project').strip() or 'مشروعي'
    chosen_date=st.date_input('اختر أي يوم من الشهر المالي',value=date.today(),key='biz_month_date')
    month=chosen_date.strftime('%Y-%m'); key=(project,month)
    st.caption(f'المشروع: {project} | الشهر: {month}')
    with st.sidebar:
        st.subheader('بيانات المشاريع')
        st.caption('البيانات محفوظة في الجلسة الحالية فقط. صدّرها قبل إغلاق التطبيق.')
        if st.button('تحميل مثال افتراضي لهذا الشهر',key='biz_demo'):
            state.biz_records[key]=dict(DEMO_MONTH); state.biz_scenarios[key]=dict(DEMO_SCENARIO); state.biz_chats.pop(key,None)
            state.biz_revision=state.get('biz_revision',0)+1; st.rerun()
        confirm=st.checkbox('أؤكد مسح بيانات هذا المشروع لهذا الشهر',key='biz_confirm')
        if st.button('مسح الشهر والمحادثة',disabled=not confirm,key='biz_delete'):
            state.biz_records.pop(key,None); state.biz_scenarios.pop(key,None); state.biz_chats.pop(key,None)
            state.biz_revision=state.get('biz_revision',0)+1; st.rerun()
    if 'biz_notice' in state: st.success(state.pop('biz_notice'))
    revision=state.get('biz_revision',0)
    prefix=f'biz:{project}:{month}:{revision}'
    m=state.biz_records.get(key); sc=state.biz_scenarios.get(key)
    result=snapshot(m,sc)
    tabs=st.tabs(['📊 الأداء المالي','📝 إدخال البيانات','🎯 نقطة التعادل والتسعير','💵 التدفقات النقدية','🤖 وكيل المشاريع','📁 تصدير'])
    with tabs[0]:
        st.subheader('الأرباح والخسائر الشهرية')
        if m is None: st.info('أضف بيانات الشهر من تبويب إدخال البيانات أو حمّل مثالاً افتراضياً من القائمة الجانبية.')
        else:
            p=result['monthly_profit']
            a,b=st.columns(2); a.metric('الإيرادات',FMT(p['revenue'])); b.metric('إجمالي التكاليف',FMT(p['total_costs']))
            c,d=st.columns(2); c.metric('الربح التشغيلي / الخسارة',FMT(p['profit'])); d.metric('هامش الربح التشغيلي',f"{p['profit_margin_pct']:.2f}%" if p['profit_margin_pct'] is not None else 'غير متاح')
            if p['profit']<0: st.warning('المشروع يسجل خسارة تشغيلية وفق الأرقام المدخلة.')
            elif p['profit']>0: st.success('الإيرادات تتجاوز التكاليف التشغيلية المدخلة.')
            else: st.info('الربح التشغيلي يساوي صفراً وفق المدخلات.')
            frame=pd.DataFrame({'البند':['الإيرادات','التكاليف المتغيرة','التكاليف الثابتة','الربح التشغيلي'],'ر.ق':[p['revenue'],p['variable_costs'],p['fixed_costs'],p['profit']]})
            st.plotly_chart(px.bar(frame,x='البند',y='ر.ق',color='البند',title='مقارنة الإيرادات والتكاليف والربح'),use_container_width=True)
            if p['total_costs']>0:
                st.plotly_chart(px.pie(frame.iloc[1:3],names='البند',values='ر.ق',hole=.45,title='هيكل التكاليف'),use_container_width=True)
            st.caption('الربح التشغيلي = الإيرادات − التكاليف المتغيرة − التكاليف الثابتة. لا يشمل الضرائب أو الفوائد إلا إذا أدرجت ضمن التكاليف.')
    with tabs[1]:
        st.subheader('تسجيل ملخص الشهر')
        st.caption('أدخل الإيرادات والتكاليف المستحقة للشهر، ثم المقبوضات والمدفوعات النقدية الفعلية بشكل منفصل. لا تُدخل البيانات المصرفية.')
        defaults=m or dict.fromkeys(MONTH_FIELDS,0)
        labels={'revenue':'إجمالي إيرادات المبيعات','variable_costs':'إجمالي التكاليف المتغيرة','fixed_costs':'إجمالي التكاليف الثابتة','opening_cash':'الرصيد النقدي في بداية الشهر','cash_in':'إجمالي المقبوضات النقدية (بما فيها التمويل إن وجد)','cash_out':'إجمالي المدفوعات النقدية (بما فيها سداد التمويل إن وجد)'}
        with st.form(prefix+':monthly'):
            values={k:st.number_input(labels[k]+' (ر.ق)',min_value=0.0,max_value=float(MAX_AMOUNT),value=float(defaults[k]),step=10.0,format='%.2f',key=prefix+':m:'+k) for k in MONTH_FIELDS}
            save=st.form_submit_button('حفظ بيانات الشهر')
        if save:
            try:
                state.biz_records[key]=validate_month(values); state.biz_chats.pop(key,None)
                state.biz_notice='تم حفظ ملخص الشهر.'; st.rerun()
            except ValueError as e: st.error(str(e))
    with tabs[2]:
        st.subheader('محاكاة المنتج ونقطة التعادل')
        st.caption('هذا نموذج لمنتج واحد بتكلفة وسعر ثابتين؛ السيناريو المتوقع مستقل عن نتائج الشهر الفعلية.')
        defaults=sc or dict(price=30,unit_cost=12,fixed_costs=1200,units=200,target_profit=2400,target_margin=25)
        with st.form(prefix+':scenario'):
            v={}
            for k,label in [('price','سعر بيع الوحدة'),('unit_cost','التكلفة المتغيرة للوحدة'),('fixed_costs','التكاليف الثابتة للفترة'),('target_profit','الربح التشغيلي المستهدف')]:
                v[k]=st.number_input(label+' (ر.ق)',min_value=0.0,max_value=float(MAX_AMOUNT),value=float(defaults[k]),step=1.0,format='%.2f',key=prefix+':s:'+k)
            v['units']=st.number_input('عدد الوحدات المتوقع بيعها',min_value=0,max_value=1_000_000_000,value=int(defaults['units']),step=1,key=prefix+':units')
            v['target_margin']=st.number_input('هامش الربح المستهدف للتسعير (%)',min_value=0.0,max_value=99.99,value=float(defaults['target_margin']),step=1.0,format='%.2f',key=prefix+':margin')
            calculate=st.form_submit_button('حفظ السيناريو وحساب النتائج')
        if calculate:
            try:
                state.biz_scenarios[key]=validate_scenario(v); state.biz_chats.pop(key,None)
                state.biz_notice='تم حساب السيناريو وحفظه.'; st.rerun()
            except ValueError as e: st.error(str(e))
        if sc is not None:
            x=result['scenario']; z=result['pricing']
            a,b=st.columns(2); a.metric('هامش المساهمة للوحدة',FMT(x['contribution_per_unit'])); b.metric('الربح التشغيلي المتوقع',FMT(x['projected_profit']))
            c,d=st.columns(2); c.metric('نقطة التعادل (وحدة)',f"{x['break_even_units']:,}" if x['break_even_units'] is not None else 'غير ممكنة'); d.metric('الوحدات لتحقيق الربح المستهدف',f"{x['target_units']:,}" if x['target_units'] is not None else 'غير ممكن')
            if x['break_even_sales'] is not None: st.metric('إيرادات بيع وحدات التعادل',FMT(x['break_even_sales']))
            if x['contribution_per_unit']<=0: st.warning('سعر البيع لا يتجاوز التكلفة المتغيرة للوحدة. زيادة المبيعات لا تحقق هامش مساهمة موجباً.')
            if z is not None:
                st.metric('الحد الأدنى للسعر لتحقيق هامش الربح المطلوب',FMT(z['minimum_price']))
                st.caption(f"التكلفة الكاملة المقدرة للوحدة: {FMT(z['full_cost_per_unit'])}، على أساس بيع {z['expected_units']:,} وحدة. هذا سعر حسابي، وليس تقديراً لسعر السوق.")
            else: st.info('أدخل عدداً موجباً من الوحدات لحساب التسعير.')
            # Show revenue and total cost across a finite range covering expected sales and near break-even.
            top=max(10,x['units'],min(x['break_even_units'] or 0,max(100,x['units']*5)))
            qs=sorted(set([round(top*i/20) for i in range(21)]))
            frame=pd.DataFrame({'الوحدات':qs,'الإيرادات':[x['price']*q for q in qs],'إجمالي التكاليف':[x['fixed_costs']+x['unit_cost']*q for q in qs]})
            st.plotly_chart(px.line(frame,x='الوحدات',y=['الإيرادات','إجمالي التكاليف'],title='تحليل نقطة التعادل حسب حجم المبيعات'),use_container_width=True)
            st.caption('نقطة التعادل = التكاليف الثابتة ÷ هامش المساهمة للوحدة، مع التقريب إلى الأعلى لعدد صحيح. الرسم قد لا يصل لنقطة التعادل إذا كانت بعيدة جداً.')
    with tabs[3]:
        st.subheader('التدفقات النقدية')
        if m is None: st.info('سجّل المقبوضات والمدفوعات والرصيد الافتتاحي أولاً.')
        else:
            x=result['cash_flow']; a,b=st.columns(2); a.metric('المقبوضات',FMT(x['cash_in'])); b.metric('المدفوعات',FMT(x['cash_out']))
            c,d=st.columns(2); c.metric('صافي التدفق النقدي',FMT(x['net_cash_flow'])); d.metric('الرصيد النقدي الختامي',FMT(x['closing_cash']))
            if x['closing_cash']<0: st.error('يوجد عجز نقدي وفق المدخلات؛ راجع توقيت المقبوضات والمدفوعات.')
            elif x['net_cash_flow']<0: st.warning('المدفوعات النقدية أكبر من المقبوضات لهذا الشهر.')
            frame=pd.DataFrame({'البند':['رصيد البداية','المقبوضات','المدفوعات','رصيد النهاية'],'ر.ق':[x['opening_cash'],x['cash_in'],-x['cash_out'],x['closing_cash']]})
            st.plotly_chart(px.bar(frame,x='البند',y='ر.ق',color='البند',title='حركة السيولة النقدية'),use_container_width=True)
            st.caption('صافي التدفق النقدي = المقبوضات − المدفوعات. قد يختلف عن الربح لأن توقيت التحصيل والدفع يختلف عن الاعتراف بالإيراد والتكلفة.')
    with tabs[4]:
        st.subheader('🤖 وكيل فلوسي للمشاريع الصغيرة')
        st.caption('يستخدم أدوات حساب فعلية للأرباح والتسعير ونقطة التعادل والسيولة. يمكنه تحليل البيانات المحفوظة أو حساب مثال افتراضي من سؤالك.')
        api_key=os.getenv('OPENAI_API_KEY','')
        try: api_key=st.secrets.get('OPENAI_API_KEY',api_key)
        except Exception: pass
        if not api_key: st.warning('أضف مفتاح OPENAI_API_KEY في Secrets لتفعيل المحادثة. الحسابات الأخرى تعمل دون مفتاح.')
        st.caption('تُرسل الأسئلة وسجل المحادثة القريب ونتائج الأدوات إلى OpenAI. استخدم بيانات افتراضية فقط.')
        if st.button('مسح محادثة المشروع',key='biz_chat_clear'):
            state.biz_chats.pop(key,None); st.rerun()
        chat=state.biz_chats.setdefault(key,[])
        for msg in chat:
            with st.chat_message(msg['role']): st.text(msg['content'])
        question=st.chat_input('مثلاً: كم وحدة أحتاج لتحقيق ربح 2000 ريال؟',disabled=not bool(api_key),key='biz_question')
        if question:
            previous=list(chat); chat.append({'role':'user','content':question})
            with st.chat_message('user'): st.text(question)
            with st.chat_message('assistant'):
                with st.spinner('أحلل بيانات المشروع...'):
                    try: answer=ask_business_agent(question,m,sc,api_key,previous)
                    except Exception: answer='تعذّر الاتصال بالوكيل. تحقق من مفتاح API والرصيد والاتصال ثم حاول مرة أخرى.'
                    st.write(answer)
            chat.append({'role':'assistant','content':answer})
    with tabs[5]:
        st.subheader('تصدير سجلات المشاريع')
        keys=sorted(set(state.biz_records)|set(state.biz_scenarios))
        rows=[]
        for k in keys:
            row={'المشروع':k[0],'الشهر':k[1]}
            for field,value in state.biz_records.get(k,{}).items(): row['actual_'+field]=value
            for field,value in state.biz_scenarios.get(k,{}).items(): row['scenario_'+field]=value
            rows.append(row)
        if rows:
            frame=pd.DataFrame(rows)
            st.dataframe(frame,use_container_width=True,hide_index=True)
            st.download_button('تنزيل جميع ملخصات المشاريع CSV',frame.to_csv(index=False).encode('utf-8-sig'),'Flosi_AI_Business.csv','text/csv')
        else: st.info('لا توجد بيانات مشاريع محفوظة.')
