import pytest
from business import monthly_results, cash_flow, sales_scenario, pricing, snapshot, DEMO_MONTH, DEMO_SCENARIO, validate_scenario
from agent import _business_tool, BUSINESS_TOOLS, TOOLS


def test_demo():
    x=snapshot(DEMO_MONTH,DEMO_SCENARIO)
    assert x['monthly_profit']['profit']==2400
    assert x['monthly_profit']['profit_margin_pct']==40
    assert x['cash_flow']['net_cash_flow']==1900
    assert x['cash_flow']['closing_cash']==2900
    assert x['scenario']['break_even_units']==67
    assert x['scenario']['break_even_sales']==2010
    assert x['scenario']['target_units']==200
    assert x['pricing']['minimum_price']==24


def test_loss():
    assert monthly_results(100,80,70)['profit']==-50
    assert monthly_results(100,80,70)['profit_margin_pct']==-50


def test_zero_revenue():
    assert monthly_results(0,0,100)['profit_margin_pct'] is None


def test_cash_deficit():
    assert cash_flow(100,100,300)['closing_cash']==-100


def test_cash_differs_from_profit():
    assert cash_flow(0,0,100)['net_cash_flow']==-100
    assert monthly_results(1000,100,100)['profit']==800

@pytest.mark.parametrize('price,cost',[(10,10),(9,10),(0,0)])
def test_impossible_break_even(price,cost):
    x=sales_scenario(price,cost,100,100,100)
    assert x['break_even_units'] is None and x['target_units'] is None


def test_zero_fixed():
    assert sales_scenario(10,4,0,10)['break_even_units']==0


def test_round_up():
    assert sales_scenario(0.3,0.1,0.6,3)['break_even_units']==3
    assert sales_scenario(20,13,100,5)['break_even_units']==15


def test_pricing_round_up():
    assert pricing(10,0,1,25)['minimum_price']==13.34
    assert pricing(10,300,100,20)['minimum_price']==16.25

@pytest.mark.parametrize('inputs',[(10,0,0,20),(10,0,1,100),(10,0,1,-1),(-1,0,1,10),(10,0,1.5,10)])
def test_invalid_pricing(inputs):
    with pytest.raises(ValueError): pricing(*inputs)

@pytest.mark.parametrize('value',[-1,None,float('nan'),float('inf'),'abc'])
def test_invalid_profit(value):
    with pytest.raises(ValueError): monthly_results(value,0,0)


def test_invalid_units():
    with pytest.raises(ValueError): sales_scenario(10,3,100,1.5)


def test_no_saved_data():
    assert snapshot(None,None)=={}
    assert 'status' in _business_tool('business_snapshot',{},None,None)


def test_zero_units_no_pricing():
    s=validate_scenario(dict(DEMO_SCENARIO,units=0))
    assert snapshot(None,s)['pricing'] is None


def test_agent_dispatch_and_separation():
    assert _business_tool('business_profit',dict(revenue=1000,variable_costs=300,fixed_costs=100),None,None)['profit']==600
    assert _business_tool('business_cash_flow',dict(opening_cash=100,cash_in=200,cash_out=150),None,None)['closing_cash']==150
    assert _business_tool('business_break_even',dict(price=35,unit_cost=14,fixed_costs=63000,units=4000,target_profit=21000),None,None)['target_units']==4000
    assert _business_tool('business_pricing',dict(unit_cost=12,fixed_costs=1200,units=200,target_margin=25),None,None)['minimum_price']==24
    assert _business_tool('business_snapshot',{},DEMO_MONTH,DEMO_SCENARIO)['monthly_profit']['profit']==2400
    assert 'error' in _business_tool('financial_summary',{},None,None)
    assert len(BUSINESS_TOOLS)==5 and len(TOOLS)==4


def test_agent_rejects_invalid_hypothetical():
    with pytest.raises(ValueError): _business_tool('business_profit',dict(revenue=-100,variable_costs=0,fixed_costs=0),None,None)


def test_agent_mock_roundtrip(monkeypatch):
    import sys, json
    from types import SimpleNamespace as NS
    from agent import ask_business_agent
    calls=[]
    class Message:
        def __init__(self,tool_calls=None,content=None):
            self.tool_calls=tool_calls; self.content=content
        def model_dump(self,**kwargs):
            return {'role':'assistant','tool_calls':[{'id':'call1','type':'function','function':{'name':'business_snapshot','arguments':'{}'}}]}
    def create(**kwargs):
        calls.append(dict(kwargs,messages=list(kwargs['messages'])))
        if len(calls)==1:
            msg=Message([NS(id='call1',function=NS(name='business_snapshot',arguments='{}'))])
        else:
            last=kwargs['messages'][-1]
            assert last['role']=='tool' and last['tool_call_id']=='call1'
            assert json.loads(last['content'])['monthly_profit']['profit']==2400
            msg=Message(content='الربح التشغيلي 2400 ريال')
        return NS(choices=[NS(message=msg)])
    monkeypatch.setitem(sys.modules,'openai',NS(OpenAI=lambda **kwargs:NS(chat=NS(completions=NS(create=create)))))
    assert ask_business_agent('كم الربح؟',DEMO_MONTH,DEMO_SCENARIO,'mock-key')=='الربح التشغيلي 2400 ريال'
    assert calls[0]['tools']==BUSINESS_TOOLS
    assert len(calls)==2
