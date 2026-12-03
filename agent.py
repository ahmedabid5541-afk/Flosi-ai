"""Flosi AI educational assistant. Only fictional, non-sensitive data should be supplied."""
import json
from finance import summary, budget, savings_plan, spending_by_category, numeric
from business import snapshot, monthly_results, cash_flow, sales_scenario, pricing

MODEL = 'gpt-4.1-mini'

TOOLS = [
    {'type':'function','function':{'name':'financial_summary','description':'Calculate the income, expenses, balance and saving rate from the current dataset.','parameters':{'type':'object','properties':{},'additionalProperties':False}}},
    {'type':'function','function':{'name':'spending_by_category','description':'Calculate expense totals by category from the current dataset.','parameters':{'type':'object','properties':{},'additionalProperties':False}}},
    {'type':'function','function':{'name':'check_budget','description':'Compare current expenses against a proposed budget in QAR.','parameters':{'type':'object','properties':{'monthly_limit':{'type':'number','description':'Budget amount in QAR, non-negative'}},'required':['monthly_limit'],'additionalProperties':False}}},
    {'type':'function','function':{'name':'calculate_savings','description':'Calculate the monthly saving needed for a target in a number of months.','parameters':{'type':'object','properties':{'goal':{'type':'number'},'months':{'type':'integer'},'already_saved':{'type':'number'}},'required':['goal','months','already_saved'],'additionalProperties':False}}}
]

SYSTEM = '''أنت فلوسي AI، وكيل مالي تعليمي لطلاب جامعة قطر. تحدث بالعربية الواضحة وبالريال القطري. لديك أدوات حسابية، ويجب استخدامها قبل ذكر أي رقم من بيانات المستخدم، ولا تخترع بيانات. البيانات المعروضة تخص الشهر المحدد فقط، وليست توقعاً للأشهر القادمة. البيانات افتراضية تعليمية، وليست سجلات مصرفية. لا تطلب كلمات مرور أو أرقام حسابات أو بطاقات. لا تقدم توصيات استثمارية شخصية أو ضمانات. قدم خطوات عملية موجزة ووضح الافتراضات. لا تدعي أنك عدلت البيانات أو الميزانية؛ أنت تقترح فقط، وأي تعديل يحتاج موافقة وتنفيذًا منفصلًا. عند وجود قلق مالي أظهر تفهمًا دون مبالغة. إذا كان الطلب خارج نطاق الإدارة المالية التعليمية، وضح حدودك بلطف.'''

def _run_tool(name, args, df):
    if name == 'financial_summary':
        return summary(df)
    if name == 'spending_by_category':
        totals = spending_by_category(df)
        return {'currency':'QAR','categories':{str(k):round(float(v),2) for k,v in totals.items()}}
    if name == 'check_budget':
        limit=numeric(args['monthly_limit'], 'الميزانية')
        if limit < 0 or limit > 1_000_000_000: return {'error':'الميزانية يجب أن تكون رقمًا غير سالب ومعقولًا'}
        return budget(df,limit)
    if name == 'calculate_savings':
        goal=numeric(args['goal'], 'الهدف'); months=numeric(args['months'], 'المدة'); saved=numeric(args['already_saved'], 'المدخرات')
        if goal < 0 or saved < 0 or months < 1 or months > 600: return {'error':'أدخل هدفًا ومدخرات غير سالبة ومدة من 1 إلى 600 شهر'}
        required=savings_plan(goal,months,saved)
        return {'monthly_required_QAR':round(float(required),2),'current_balance_QAR':round(float(summary(df)['balance']),2),'months':months}
    return {'error':'أداة غير معروفة'}

def _ask(question, api_key, history, system, tools, runner):
    from openai import OpenAI
    if not api_key: raise ValueError('مفتاح API غير موجود في Streamlit Secrets')
    if not question.strip(): raise ValueError('اكتب سؤالًا أولًا')
    client=OpenAI(api_key=api_key, timeout=25.0, max_retries=1)
    messages=[{'role':'system','content':system}]
    for msg in (history or [])[-8:]:
        if msg.get('role') in ('user','assistant') and isinstance(msg.get('content'),str):
            messages.append({'role':msg['role'],'content':msg['content'][:2000]})
    messages.append({'role':'user','content':question[:2000]})
    for _ in range(4):
        response=client.chat.completions.create(model=MODEL,messages=messages,tools=tools,tool_choice='auto',temperature=0.2,max_tokens=650)
        msg=response.choices[0].message
        if not msg.tool_calls:
            return msg.content or 'لم أتمكن من إنشاء إجابة. حاول مرة أخرى.'
        messages.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            try:
                args=json.loads(call.function.arguments or '{}')
                result=runner(call.function.name,args)
            except Exception as exc:
                result={'error':str(exc)}
            messages.append({'role':'tool','tool_call_id':call.id,'content':json.dumps(result,ensure_ascii=False,default=str)})
    return 'تعذّر إكمال التحليل في عدد الخطوات المسموح. جرّب سؤالًا أكثر تحديدًا.'


def ask_agent(question, df, api_key, history=None):
    return _ask(question,api_key,history,SYSTEM,TOOLS,lambda name,args:_run_tool(name,args,df))


def _schema(name, description, fields):
    props={k:{'type':v,'description':d} for k,v,d in fields}
    return {'type':'function','function':{'name':name,'description':description,'parameters':{'type':'object','properties':props,'required':list(props),'additionalProperties':False}}}


BUSINESS_TOOLS=[
    _schema('business_snapshot','Read saved actual monthly profit and cash flow, and the separate saved hypothetical sales and pricing scenario. Missing sections mean no data saved.',[]),
    _schema('business_profit','Calculate operating profit and margin for hypothetical monthly figures.',[(k,'number','Nonnegative amount in QAR') for k in ['revenue','variable_costs','fixed_costs']]),
    _schema('business_cash_flow','Calculate net cash flow and closing cash for hypothetical figures.',[(k,'number','Nonnegative amount in QAR') for k in ['opening_cash','cash_in','cash_out']]),
    _schema('business_break_even','Single-product sales scenario: contribution, break-even units, target profit units and projected profit.', [('price','number','Selling price per unit in QAR'),('unit_cost','number','Variable cost per unit in QAR'),('fixed_costs','number','Fixed costs for the same period in QAR'),('units','integer','Expected units sold, nonnegative'),('target_profit','number','Target operating profit in QAR, nonnegative')]),
    _schema('business_pricing','Minimum price for a target operating profit margin based on expected volume and full cost.', [('unit_cost','number','Variable cost per unit in QAR'),('fixed_costs','number','Fixed costs for the same period in QAR'),('units','integer','Positive expected sales units'),('target_margin','number','Target profit margin as a percent from 0 to less than 100')]),
]

BUSINESS_SYSTEM=SYSTEM+'''\nأنت الآن في وضع المشاريع الصغيرة. لا توجد لديك بيانات مالية شخصية؛ لا تخلط الوضعين. استخدم business_snapshot عند طلب تحليل المشروع المحفوظ أو الرجوع إلى أرقامه، واستخدم الأدوات الحسابية الأخرى لأي محاكاة رقمية. إذا لم تتوفر مدخلات لازمة اسأل عنها، ولا تفترض أرقاماً دون توضيح أنها افتراضية. فرّق بين الربح التشغيلي والتدفق النقدي، وبين البيانات الفعلية المحفوظة والسيناريو المتوقع. نقطة التعادل والتسعير لمنتج واحد، مع افتراض ثبات السعر والتكلفة وحجم المبيعات المتوقع. لا تعد بأرباح ولا تعتبر السعر الحسابي سعر السوق. لا تعدّل سجلات المشروع أو السيناريو. إذا كانت النتائج غير ممكنة أو غير معرفة، اشرح السبب.'''


def _business_tool(name,args,month_record,scenario_record):
    if name=='business_snapshot':
        if args: raise ValueError('هذه الأداة لا تحتاج مدخلات')
        result=snapshot(month_record,scenario_record)
        return result or {'status':'لا توجد بيانات محفوظة لهذا المشروع والشهر'}
    functions={'business_profit':monthly_results,'business_cash_flow':cash_flow,'business_break_even':sales_scenario,'business_pricing':pricing}
    if name not in functions: return {'error':'أداة غير معروفة'}
    return functions[name](**args)


def ask_business_agent(question,month_record,scenario_record,api_key,history=None):
    return _ask(question,api_key,history,BUSINESS_SYSTEM,BUSINESS_TOOLS,lambda name,args:_business_tool(name,args,month_record,scenario_record))
