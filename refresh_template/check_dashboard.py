"""Run Streamlit AppTest against the local generated artifacts."""
from streamlit.testing.v1 import AppTest

def check(at):
    if len(at.exception) or len(at.error):
        raise AssertionError(str([e.value for e in at.exception]) + str([e.value for e in at.error]))
    assert len(at.tabs)==4, 'Expected four dashboard tabs'
    assert len(at.metric)==4, 'Expected four summary metrics'

if __name__=='__main__':
    for mode in ['published','observed']:
        for exchange in ['Both','HKEX','KRX']:
            at=AppTest.from_file('dashboard.py',default_timeout=60).run(); check(at)
            at.sidebar.radio[0].set_value(mode).run(); check(at)
            at.sidebar.selectbox[1].set_value(exchange).run(); check(at)
            assert int(at.metric[0].value)==(10 if exchange=='Both' else 5)
            at.main.radio[0].set_value('sentiment').run(); check(at)
            at.sidebar.selectbox[0].set_value('ridge_price').run(); check(at)
            at.main.selectbox[1].set_value('social_present').run(); check(at)
            print('PASS',mode,exchange)
    print('6 dashboard scenarios passed. Browser downloads and chart gestures still require manual checks.')
