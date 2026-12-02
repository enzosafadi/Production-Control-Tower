"""Finite-capacity, nonpreemptive scheduling with explicit constraints.

Greedy dispatch heuristic, not a mathematical optimizer or a predictive model.
All times are elapsed planning hours; crews are dedicated to each work center.
"""
from math import isfinite
import pandas as pd


def demo_data():
    centers = pd.DataFrame([
        ('CNC-01', 'Precision machining', 'Machining', 1.0, 110),
        ('CNC-02', 'Flexible machining', 'Machining', .8, 95),
        ('ASM-01', 'Final assembly', 'Assembly', 1.0, 75),
        ('QAL-01', 'Quality laboratory', 'Inspection', 1.0, 85),
    ], columns=['center','name','skill','speed','hourly_cost'])
    rows = []
    for i in range(1,13):
        machining = f'WO-{i:03}-M'
        assembly = f'WO-{i:03}-A'
        due = 14 + i * 2
        release = 9 if i in (3,8) else 0
        rows.extend([
            (machining, f'Actuator batch {i:02}', 'Machining', 3+i%4, 0.5, release, due-4, 1+i%3, '', 18000+i*700),
            (assembly, f'Actuator batch {i:02}', 'Assembly', 1.5+i%3, 0.25, 0, due-1, 1+i%3, machining, 0),
            (f'WO-{i:03}-Q', f'Actuator batch {i:02}', 'Inspection', .75, .1, 0, due, 1+i%3, assembly, 0),
        ])
    orders = pd.DataFrame(rows, columns=['order','product','skill','run_hours','setup_hours','release','due','priority','predecessor','value'])
    return orders, centers


def validate_inputs(orders, centers):
    if orders.empty or centers.empty:
        raise ValueError('Orders and work centers must not be empty.')
    if orders.order.duplicated().any() or centers.center.duplicated().any():
        raise ValueError('Order and work-center IDs must be unique.')
    for frame, columns in [(orders,['run_hours','setup_hours','release','due','priority','value']), (centers,['speed','hourly_cost'])]:
        for col in columns:
            if not all(isfinite(float(v)) and float(v) >= 0 for v in frame[col]):
                raise ValueError(f'{col} must contain finite nonnegative numbers.')
    if (centers.speed <= 0).any() or (orders.run_hours <= 0).any():
        raise ValueError('Run hours and speed must be positive.')
    if not set(orders.skill).issubset(set(centers.skill)):
        raise ValueError('Some required skills have no compatible work center.')
    ids = set(orders.order)
    if any(p and p not in ids for p in orders.predecessor):
        raise ValueError('Unknown predecessor.')


def first_slot(earliest, duration, occupied):
    start = earliest
    for left, right in sorted(occupied):
        if start + duration <= left:
            break
        if start < right:
            start = right
    return start


def schedule(orders, centers, *, rule='Due date', horizon=40, outage_center=None,
             outage_start=0, outage_hours=0, demand_factor=1.0):
    validate_inputs(orders, centers)
    for v in (horizon, outage_start, outage_hours, demand_factor):
        if not isfinite(float(v)) or v < 0:
            raise ValueError('Scenario parameters must be finite and nonnegative.')
    if horizon <= 0 or demand_factor <= 0:
        raise ValueError('Horizon and demand factor must be positive.')
    if rule not in ('Due date', 'Priority', 'Shortest processing'):
        raise ValueError('Unsupported dispatch rule.')
    if outage_center is not None and outage_center not in set(centers.center):
        raise ValueError('Unknown outage work center.')
    occupied = {c: [] for c in centers.center}
    if outage_center and outage_hours:
        occupied[outage_center].append((outage_start, outage_start+outage_hours))
    pending = orders.to_dict('records'); completed = {}; rows = []
    while pending:
        ready = [r for r in pending if not r['predecessor'] or r['predecessor'] in completed]
        if not ready:
            raise ValueError('Dependency cycle prevents scheduling.')
        keys = {'Due date':lambda r:(r['due'],r['priority'],r['order']),
                'Priority':lambda r:(r['priority'],r['due'],r['order']),
                'Shortest processing':lambda r:(r['run_hours'],r['due'],r['order'])}
        job = min(ready,key=keys[rule])
        earliest = max(job['release'], completed.get(job['predecessor'],0))
        choices=[]
        for c in centers.loc[centers.skill == job['skill']].to_dict('records'):
            duration=job['setup_hours']+job['run_hours']*demand_factor/c['speed']
            start=first_slot(earliest,duration,occupied[c['center']])
            choices.append((start+duration,start,c['center'],duration,c['hourly_cost']))
        end,start,center,duration,cost=min(choices)
        occupied[center].append((start,end)); completed[job['order']]=end
        rows.append(dict(job,center=center,start=start,end=end,duration=duration,
                         late_hours=max(0,end-job['due']),cost=duration*cost,
                         outside_horizon=end>horizon))
        pending.remove(job)
    result=pd.DataFrame(rows)
    return result


def summarize(result, horizon=40):
    final=result.loc[result.skill=='Inspection']
    if final.empty: final=result
    return dict(operations=len(result),late_orders=int((final.late_hours>0).sum()),
                on_time_pct=float((final.late_hours<=0).mean()*100),
                makespan=float(result.end.max()),cost=float(result.cost.sum()),
                beyond_horizon=int(result.outside_horizon.sum()))


def center_load(result, centers, horizon=40, outage_center=None, outage_start=0, outage_hours=0):
    frame=centers[['center','name']].copy()
    loads=result.groupby('center').duration.sum()
    frame['load_hours']=frame.center.map(loads).fillna(0)
    overlap=max(0,min(horizon,outage_start+outage_hours)-min(horizon,outage_start))
    frame['available_hours']=[horizon-(overlap if c==outage_center else 0) for c in frame.center]
    frame['load_ratio']=frame.apply(lambda r:r.load_hours/r.available_hours if r.available_hours else float('inf'),axis=1)
    return frame


def oee(planned, downtime, ideal_cycle, total, good):
    if not all(isfinite(float(v)) for v in (planned,downtime,ideal_cycle,total,good)):
        raise ValueError('OEE inputs must be finite.')
    if planned<=0 or not 0<=downtime<planned or ideal_cycle<=0 or total<=0 or not 0<=good<=total:
        raise ValueError('Check shift time, downtime, cycle time and unit counts.')
    availability=(planned-downtime)/planned
    performance=ideal_cycle*total/(planned-downtime)
    if performance>1+1e-9:
        raise ValueError('Ideal cycle and output imply performance above 100%; verify inputs.')
    quality=good/total
    return dict(availability=availability,performance=performance,quality=quality,oee=availability*performance*quality)
