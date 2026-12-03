"""Educational single-product business calculations in QAR, independent of Streamlit."""
import math
from finance import numeric

MONTH_FIELDS = ('revenue', 'variable_costs', 'fixed_costs', 'opening_cash', 'cash_in', 'cash_out')
SCENARIO_FIELDS = ('price', 'unit_cost', 'fixed_costs', 'units', 'target_profit', 'target_margin')
DEMO_MONTH = dict(revenue=6000, variable_costs=2400, fixed_costs=1200, opening_cash=1000, cash_in=5700, cash_out=3800)
DEMO_SCENARIO = dict(price=30, unit_cost=12, fixed_costs=1200, units=200, target_profit=2400, target_margin=25)


def monthly_results(revenue, variable_costs, fixed_costs):
    r,v,f = (numeric(x) for x in (revenue, variable_costs, fixed_costs))
    profit = r-v-f
    return dict(revenue=r, variable_costs=v, fixed_costs=f, total_costs=round(v+f,2), contribution=round(r-v,2), profit=round(profit,2), profit_margin_pct=round(profit/r*100,2) if r else None)


def cash_flow(opening_cash, cash_in, cash_out):
    opening,received,paid=(numeric(x) for x in (opening_cash,cash_in,cash_out))
    return dict(opening_cash=opening,cash_in=received,cash_out=paid,net_cash_flow=round(received-paid,2),closing_cash=round(opening+received-paid,2))


def sales_scenario(price, unit_cost, fixed_costs, units, target_profit=0):
    p,c,f,q,t=(numeric(x) for x in (price,unit_cost,fixed_costs,units,target_profit))
    if not q.is_integer(): raise ValueError('عدد الوحدات يجب أن يكون عدداً صحيحاً')
    # Round contribution to cents; avoid binary floating-point ceiling errors.
    from decimal import Decimal, ROUND_CEILING
    p_d,c_d,f_d,t_d=(Decimal(str(x)) for x in (p,c,f,t))
    cm=p_d-c_d
    def required(amount):
        if amount==0: return 0
        return int((amount/cm).to_integral_value(rounding=ROUND_CEILING)) if cm>0 else None
    be=required(f_d); target=required(f_d+t_d)
    # Zero units with zero fixed costs reaches zero profit, but a negative contribution never sustains profitable sales.
    revenue=p*q; cost=c*q; profit=revenue-cost-f
    return dict(price=p,unit_cost=c,fixed_costs=f,units=int(q),target_profit=t,contribution_per_unit=round(float(cm),2),contribution_margin_pct=round(float(cm)/p*100,2) if p else None,break_even_units=be,break_even_sales=round(be*p,2) if be is not None else None,target_units=target,projected_revenue=round(revenue,2),projected_variable_costs=round(cost,2),projected_profit=round(profit,2))


def pricing(unit_cost, fixed_costs, units, target_margin):
    c,f,q,m=(numeric(x) for x in (unit_cost,fixed_costs,units,target_margin))
    if q<1 or not q.is_integer(): raise ValueError('أدخل عدداً صحيحاً موجباً من الوحدات لتوزيع التكاليف الثابتة')
    if m>=100: raise ValueError('هامش الربح المطلوب يجب أن يكون أقل من 100%')
    from decimal import Decimal, ROUND_CEILING
    c,f,q,m=(Decimal(str(x)) for x in (c,f,q,m))
    full=c+f/q
    suggested=(full/(1-m/100)).quantize(Decimal('.01'),rounding=ROUND_CEILING)
    return dict(full_cost_per_unit=round(float(full),2),target_margin_pct=float(m),minimum_price=float(suggested),expected_units=int(q))


def validate_month(record):
    return {key:numeric(record[key],key) for key in MONTH_FIELDS}


def validate_scenario(record):
    clean={key:numeric(record[key],key) for key in SCENARIO_FIELDS}
    sales_scenario(**{k:v for k,v in clean.items() if k!='target_margin'})
    # Zero forecast units are allowed for break-even, but pricing is unavailable.
    if clean['target_margin']>=100: raise ValueError('هامش الربح المطلوب يجب أن يكون أقل من 100%')
    return clean


def snapshot(month_record, scenario_record):
    result={}
    if month_record is not None:
        m=validate_month(month_record)
        result['monthly_profit']=monthly_results(m['revenue'],m['variable_costs'],m['fixed_costs'])
        result['cash_flow']=cash_flow(m['opening_cash'],m['cash_in'],m['cash_out'])
    if scenario_record is not None:
        s=validate_scenario(scenario_record)
        result['scenario']=sales_scenario(**{k:v for k,v in s.items() if k!='target_margin'})
        result['pricing']=pricing(s['unit_cost'],s['fixed_costs'],s['units'],s['target_margin']) if s['units'] else None
    return result
