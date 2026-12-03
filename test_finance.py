from pathlib import Path
import pandas as pd
import pytest
from finance import REQUIRED, validate, summary, budget, savings_plan, for_month, spending_by_category

@pytest.fixture
def sample():
    return pd.read_csv(Path(__file__).parent/'Flosi_AI_Clean_Data.csv')

def test_original_sample(sample):
    assert summary(sample)=={'income':2300.0,'expense':1244.0,'balance':1056.0,'saving_rate':45.9}
    assert budget(sample,1500)['remaining']==256
    assert spending_by_category(sample).sum()==1244

def test_empty():
    assert summary(pd.DataFrame(columns=REQUIRED))['balance']==0

@pytest.mark.parametrize('value',[-1,float('inf'),float('nan'),'abc',1e10,None])
def test_bad_amount(sample,value):
    sample['المبلغ (ر.ق)']=sample['المبلغ (ر.ق)'].astype(object)
    sample.loc[0,'المبلغ (ر.ق)']=value
    with pytest.raises(ValueError): validate(sample)

@pytest.mark.parametrize('column,value',[('التاريخ','2026-02-30'),('التاريخ','2026-1-1'),('نوع العملية','تحويل'),('الفئة',' '),('الفئة',None)])
def test_bad_fields(sample,column,value):
    sample.loc[0,column]=value
    with pytest.raises(ValueError): validate(sample)

def test_missing_column(sample):
    with pytest.raises(ValueError): validate(sample.drop(columns=['الفئة']))

def test_optional_note_and_whitespace(sample):
    sample.loc[0,'الوصف']=None
    sample.loc[0,'نوع العملية']=' دخل '
    assert validate(sample).loc[0,'الوصف']==''

def test_month(sample):
    extra=pd.DataFrame([['2026-12-01','دخل','عمل جزئي',1000,'']],columns=REQUIRED)
    data=pd.concat([sample,extra],ignore_index=True)
    assert summary(for_month(data,'2026-11'))['income']==2300
    assert summary(for_month(data,'2026-12'))['income']==1000

@pytest.mark.parametrize('goal,months,saved,result',[(3000,6,0,500),(1500,6,0,250),(3000,6,4000,0)])
def test_savings(goal,months,saved,result):
    assert savings_plan(goal,months,saved)==result

@pytest.mark.parametrize('goal,months,saved',[(-1,6,0),(100,0,0),(100,2.5,0),(100,601,0),(100,6,-1),(float('inf'),6,0)])
def test_invalid_savings(goal,months,saved):
    with pytest.raises(ValueError): savings_plan(goal,months,saved)

def test_bad_budget(sample):
    with pytest.raises(ValueError): budget(sample,-1)
