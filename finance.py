"""Deterministic financial calculations for fictional data in QAR."""
import math
import pandas as pd

REQUIRED = ['التاريخ','نوع العملية','الفئة','المبلغ (ر.ق)','الوصف']
MAX_AMOUNT = 1_000_000_000

def numeric(value, label='المبلغ'):
    if isinstance(value, bool):
        raise ValueError(f'{label}: أدخل رقماً صالحاً')
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f'{label}: أدخل رقماً صالحاً') from None
    if not math.isfinite(value) or not 0 <= value <= MAX_AMOUNT:
        raise ValueError(f'{label}: يجب أن يكون رقماً محدوداً بين صفر ومليار ريال')
    return value

def validate(df):
    if not isinstance(df, pd.DataFrame):
        raise ValueError('البيانات غير صالحة')
    if df.columns.duplicated().any():
        raise ValueError('يوجد تكرار في أسماء الأعمدة')
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError('أعمدة ناقصة: '+', '.join(sorted(missing)))
    if len(df) > 10000:
        raise ValueError('الحد الأقصى 10,000 عملية في الملف التعليمي')
    out = df[REQUIRED].copy()
    for c in ['التاريخ','نوع العملية','الفئة']:
        out[c] = out[c].astype('string').str.strip()
        if out[c].isna().any() or out[c].eq('').any():
            raise ValueError(f'حقل ناقص: {c}')
    out['الوصف'] = out['الوصف'].fillna('').astype(str).str.strip()
    if not out['نوع العملية'].isin(['دخل','مصروف']).all():
        raise ValueError('نوع العملية يجب أن يكون دخل أو مصروف')
    out['المبلغ (ر.ق)'] = out['المبلغ (ر.ق)'].map(numeric)
    if not out['التاريخ'].str.fullmatch(r'\d{4}-\d{2}-\d{2}').all():
        raise ValueError('صيغة التاريخ المطلوبة YYYY-MM-DD')
    dates = pd.to_datetime(out['التاريخ'],format='%Y-%m-%d',errors='coerce')
    if dates.isna().any():
        raise ValueError('يوجد تاريخ غير صالح')
    out['التاريخ'] = dates.dt.strftime('%Y-%m-%d')
    return out.reset_index(drop=True)

def summary(df):
    df=validate(df)
    inc=round(float(df.loc[df['نوع العملية']=='دخل','المبلغ (ر.ق)'].sum()),2)
    exp=round(float(df.loc[df['نوع العملية']=='مصروف','المبلغ (ر.ق)'].sum()),2)
    return {'income':inc,'expense':exp,'balance':round(inc-exp,2),'saving_rate':round((inc-exp)/inc*100,1) if inc else 0}

def budget(df,limit):
    limit=numeric(limit,'الميزانية')
    s=summary(df)
    return {'limit':limit,'spent':s['expense'],'remaining':round(limit-s['expense'],2)}

def savings_plan(goal,months,current=0):
    goal=numeric(goal,'الهدف'); current=numeric(current,'المدخرات')
    months=numeric(months,'المدة')
    if not 1<=months<=600 or not months.is_integer():
        raise ValueError('المدة يجب أن تكون عدداً صحيحاً من 1 إلى 600 شهر')
    return round(max(0,goal-current)/months,2)

def guidance(df,monthly_budget):
    s=summary(df); b=budget(df,monthly_budget)
    if s['income']==0: return 'أدخل دخلاً شهرياً لتقييم قدرتك على الادخار.'
    if s['balance']<0: return 'مصروفاتك تتجاوز دخلك. راجع البنود غير الأساسية وحدد سقفاً لها.'
    if b['remaining']<0: return 'تجاوزت الميزانية المحددة. راجع أعلى فئات الإنفاق وخفّض المصروفات الاختيارية.'
    return 'أنت ضمن الميزانية الحالية. خصص جزءاً من الفائض لهدف ادخار واضح.'

def for_month(df,month):
    df=validate(df)
    return df[df['التاريخ'].str.startswith(month+'-')].copy()

def spending_by_category(df):
    df=validate(df)
    return df[df['نوع العملية']=='مصروف'].groupby('الفئة')['المبلغ (ر.ق)'].sum().sort_values(ascending=False)
