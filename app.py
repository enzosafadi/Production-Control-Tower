"""Production Control Tower: connected, deterministic manufacturing planning."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import runpy

import pandas as pd
import plotly.express as px
import streamlit as st

from planning import demo_data, schedule, summarize, center_load, oee
from review_store import save_scenario, decide, records

st.set_page_config(page_title='Production Control Tower', page_icon='🏭',layout='wide')
st.markdown('''<style>
.stApp{background:#e8ebee;color:#242a32} [data-testid="stHeader"]{background:#e8ebee}
[data-testid="stSidebar"]{background:#252a32} [data-testid="stSidebar"] label,[data-testid="stSidebar"] p,[data-testid="stSidebar"] h2{color:#f1f3f5}
.block-container{max-width:1700px;padding-top:2rem} h1{font-size:2.1rem!important;letter-spacing:-.04em} h2{font-size:1.4rem!important} h3{font-size:1.1rem!important}
[data-testid="stMetric"]{background:#fff;border:1px solid #cdd2d8;border-top:3px solid #bc963e;border-radius:6px;padding:14px}
[data-testid="stMetricValue"]{font-size:1.8rem;color:#27333f}
[data-testid="stDataFrame"],[data-testid="stPlotlyChart"]{border:1px solid #ccd2d9;border-radius:6px;background:white}
.stButton button[kind="primary"]{background:#ad2638;color:white;border-color:#ad2638}
.tower-header{background:linear-gradient(100deg,#242a32,#45505d);color:white;padding:20px 26px;border-left:4px solid #d0ae5c;border-radius:6px;margin-bottom:18px}
.tower-header strong{font-size:25px}.tower-header small{color:#d6be85;font-size:14px}
.stApp::after{content:"";position:fixed;inset:9px;pointer-events:none;border:2px solid transparent;border-image:linear-gradient(135deg,#d5b363,transparent 15%,transparent 85%,#d5b363) 1;z-index:999}
</style>''',unsafe_allow_html=True)
with st.sidebar:
    st.markdown('## PRODUCTION\nCONTROL TOWER')
    st.caption('OPERATIONS WORKSPACE · v2.0')
    page=st.radio('Workspace',['Control room','Schedule & work orders','Scenario laboratory','Equipment & OEE','Review & audit','Project register'])
    st.divider()
    st.caption('Synthetic manufacturing data\n12 batches · 36 operations · 4 work centers')
    st.caption('Deterministic planning · dedicated crews · local storage')
if page=='Project register':
    runpy.run_path(str(Path(__file__).with_name('legacy_app.py')))
    st.stop()

st.markdown('<div class="tower-header"><small>MANUFACTURING OPERATIONS / PLANNING WORKSPACE</small><br><strong>Production Control Tower</strong><br>Finite capacity · Material readiness · Equipment availability · Decision review</div>',unsafe_allow_html=True)
st.caption('DEMONSTRATION · Synthetic data · Elapsed planning hours · No live ERP, machine connection or production execution')
orders,centers=demo_data()
# One coherent editable input snapshot drives every production workspace.
orders=st.session_state.get('production_orders',orders)
centers=st.session_state.get('production_centers',centers)
horizon=40
baseline=schedule(orders,centers,horizon=horizon)
base=summarize(baseline,horizon)
load=center_load(baseline,centers,horizon)


def metrics(values, comparison=None):
    cols=st.columns(5)
    for col,(label,key,fmt) in zip(cols,[('On-time batches','on_time_pct','{:.0f}%'),('Late batches','late_orders','{:d}'),('Schedule span','makespan','{:.1f} h'),('Modeled processing cost','cost','${:,.0f}'),('Beyond 40 h','beyond_horizon','{:d}')]):
        delta=None
        if comparison is not None: delta=f"{values[key]-comparison[key]:+.1f} vs baseline"
        col.metric(label,fmt.format(values[key]),delta,delta_color='normal' if key=='on_time_pct' else 'inverse')


def gantt(result):
    epoch=datetime(2026,12,2,8)
    display=result.copy()
    display['Start']=[epoch+timedelta(hours=x) for x in display.start]
    display['Finish']=[epoch+timedelta(hours=x) for x in display.end]
    display['Outcome']=display.late_hours.map(lambda x:'Late' if x>0 else 'On time')
    fig=px.timeline(display,x_start='Start',x_end='Finish',y='center',color='Outcome',hover_name='order',hover_data=['product','start','end','due','late_hours'],color_discrete_map={'Late':'#b74953','On time':'#457d87'})
    fig.update_yaxes(autorange='reversed',title=None)
    fig.update_layout(height=310,margin=dict(l=10,r=10,t=15,b=10),paper_bgcolor='white',plot_bgcolor='#f5f6f7',legend=dict(orientation='h',y=1.2),xaxis_title='Illustrative continuous timeline · no shift calendar')
    st.plotly_chart(fig,width='stretch')


def brief(result):
    final=result.loc[result.skill=='Inspection']
    late=final.loc[final.late_hours>0].sort_values('late_hours',ascending=False)
    if late.empty: st.success('All batch inspection operations finish by their due time in this scenario.')
    else:
        worst=late.iloc[0]
        st.warning(f"{len(late)} batches miss their inspection due time. Largest miss: {worst['product']} by {worst.late_hours:.1f} hours.")
    st.caption('Rule-based explanation computed from this schedule. No generative AI model is connected.')

if page=='Control room':
    st.subheader('Plant performance & dispatch readiness')
    metrics(base)
    left,right=st.columns([1.65,1])
    with left:
        st.markdown('### Finite-capacity production schedule')
        gantt(baseline)
    with right:
        st.markdown('### Constraint load / net available capacity')
        shown=load.copy();shown['Load / capacity']=shown.load_ratio.map(lambda x:f'{x:.0%}')
        st.dataframe(shown[['center','load_hours','available_hours','Load / capacity']],hide_index=True,width='stretch')
        bottleneck=load.sort_values('load_ratio',ascending=False).iloc[0]
        st.error(f"Planning constraint: {bottleneck.center} · {bottleneck.load_ratio:.0%} of 40-hour capacity")
        st.caption('Load includes all queued work, including operations finishing beyond the planning horizon. Capacity ratios may exceed 100%.')
    left,right=st.columns([1.65,1])
    with left:
        st.markdown('### Delivery exceptions · final inspection')
        st.dataframe(baseline.loc[(baseline.skill=='Inspection') & (baseline.late_hours>0),['order','product','due','end','late_hours']].round(1),hide_index=True,width='stretch',height=220)
    with right:
        st.markdown('### Planner decision brief')
        brief(baseline)
        st.write(f"**Material readiness:** {int((orders.release>0).sum())} operations have delayed release.")
        st.write('Compare a machine outage, increased run demand or a different dispatch rule in the Scenario laboratory.')

elif page=='Schedule & work orders':
    st.subheader('Work orders & resource model')
    st.caption('Edit the session snapshot, validate and apply it. Priority 1 is highest. Dependencies must be acyclic. Edits do not change saved scenarios.')
    with st.form('planning_inputs'):
        edited=st.data_editor(orders,hide_index=True,width='stretch',disabled=['order'],key='orders_editor')
        st.markdown('### Work centers · dedicated crew per center')
        edited_centers=st.data_editor(centers,hide_index=True,width='stretch',disabled=['center'],key='center_editor')
        applied=st.form_submit_button('Validate and apply inputs',type='primary')
    if applied:
        try:
            schedule(edited,edited_centers)
            st.session_state['production_orders']=edited.copy()
            st.session_state['production_centers']=edited_centers.copy()
            st.rerun()
        except (ValueError,TypeError) as exc: st.error(str(exc))
    st.markdown('### Dispatch schedule')
    gantt(baseline)
    st.dataframe(baseline[['order','center','predecessor','release','start','end','due','late_hours','outside_horizon']].round(2),hide_index=True,width='stretch')
    st.download_button('Export baseline schedule',baseline.to_csv(index=False),'production_schedule.csv','text/csv')

elif page=='Scenario laboratory':
    st.subheader('Disruption simulation & scenario comparison')
    c1,c2,c3,c4=st.columns(4)
    rule=c1.selectbox('Dispatch rule',['Due date','Priority','Shortest processing'])
    machine=c2.selectbox('Affected work center',['None']+centers.center.tolist())
    start=c3.number_input('Outage starts at hour',min_value=0.0,max_value=120.0,value=8.0)
    duration=c4.number_input('Outage duration (hours)',min_value=0.0,max_value=120.0,value=6.0)
    factor=st.slider('Run-time demand multiplier',.5,2.0,1.0,.1,help='Scales processing time only; setup, release dates and commercial values are unchanged.')
    result=schedule(orders,centers,rule=rule,outage_center=None if machine=='None' else machine,outage_start=start,outage_hours=duration,demand_factor=factor)
    summary=summarize(result)
    metrics(summary,base)
    gantt(result)
    brief(result)
    scenario_load=center_load(result,centers,outage_center=None if machine=='None' else machine,outage_start=start,outage_hours=duration)
    st.dataframe(scenario_load,width='stretch',hide_index=True)
    st.markdown('### Submit scenario for local review')
    with st.form('submit_scenario'):
        name=st.text_input('Scenario name')
        actor=st.text_input('Planner name')
        note=st.text_area('Decision rationale')
        submit=st.form_submit_button('Submit for review',type='primary')
    if submit:
        payload=dict(inputs=dict(rule=rule,outage_center=machine,outage_start=start,outage_hours=duration,demand_factor=factor,horizon=horizon),orders=orders.to_dict('records'),centers=centers.to_dict('records'),baseline=base,summary=summary,schedule=result.to_dict('records'))
        try:
            sid=save_scenario(name,payload,actor,note)
            st.success(f'Scenario {sid} saved with its complete input snapshot and schedule.')
        except ValueError as exc: st.error(str(exc))
    st.caption('Scenarios persist locally in SQLite. Submission does not dispatch work or notify anyone.')

elif page=='Equipment & OEE':
    st.subheader('Equipment effectiveness & maintenance impact')
    st.caption('Editable shift observations · synthetic defaults · no live sensor feed or failure prediction')
    c1,c2,c3,c4,c5=st.columns(5)
    planned=c1.number_input('Planned time (min)',min_value=1.0,value=480.0)
    downtime=c2.number_input('Downtime (min)',min_value=0.0,value=45.0)
    ideal=c3.number_input('Ideal cycle (min/unit)',min_value=.01,value=1.0)
    total=c4.number_input('Total units',min_value=1,value=380)
    good=c5.number_input('Good units',min_value=0,value=365)
    try:
        values=oee(planned,downtime,ideal,total,good)
        for col,(key,value) in zip(st.columns(4),values.items()): col.metric(key.title(),f'{value:.1%}')
        st.write('**OEE = Availability × Performance × Quality.** Confirm ideal cycle and observation boundaries before comparing shifts.')
    except ValueError as exc: st.error(str(exc))
    st.markdown('### Maintenance planning handoff')
    st.info('Use the Scenario laboratory to block a work center for planned maintenance and compare delivery and capacity impacts before saving a review request.')
    st.dataframe(centers,width='stretch',hide_index=True)

elif page=='Review & audit':
    st.subheader('Scenario review register & decision history')
    st.warning('Local single-user demonstration. Planner/reviewer names are user-entered, not authenticated. Acceptance records planning intent; it grants no production authority.')
    saved,events=records()
    if saved:
        st.dataframe(pd.DataFrame([(r[0],r[1],r[2],r[4]) for r in saved],columns=['ID','Scenario','Status','Created UTC']),width='stretch',hide_index=True)
        pending=[r for r in saved if r[2]=='Pending review']
        if pending:
            selected=st.selectbox('Pending scenario',[r[0] for r in pending])
            payload=json.loads(next(r[3] for r in pending if r[0]==selected))
            st.json({'inputs':payload['inputs'],'baseline':payload['baseline'],'scenario':payload['summary']},expanded=False)
            with st.form('review_scenario'):
                reviewer=st.text_input('Reviewer name')
                decision=st.selectbox('Decision',['Accepted for planning','Rejected'])
                reason=st.text_area('Review reason')
                commit=st.form_submit_button('Record review decision',type='primary')
            if commit:
                try:
                    decide(selected,decision,reviewer,reason)
                    st.rerun()
                except ValueError as exc: st.error(str(exc))
        st.markdown('### Append-only application event history')
        st.dataframe(pd.DataFrame(events,columns=['Scenario','Event','Actor (unverified)','Note','Time UTC']),width='stretch',hide_index=True)
        st.caption('Events are append-only through this application; the local database is not tamper-proof.')
        st.download_button('Export scenarios and audit events',json.dumps({'scenarios':[dict(id=r[0],name=r[1],status=r[2],snapshot=json.loads(r[3]),created=r[4]) for r in saved],'events':events},indent=2),'production_review_export.json','application/json')
    else: st.info('Save a scenario from the Scenario laboratory to begin a review.')
