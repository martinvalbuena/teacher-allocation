import pandas as pd
from collections import defaultdict, deque

# ------------------------------------------------
# 1. LOAD DATA
# ------------------------------------------------

print("Loading data...")
df = pd.read_csv("teachers_prefs.csv")
df = df.dropna(subset=["codigo_id", "puesto"])
df = df.sort_values(["codigo_id", "prioridad"])

score_cols = ["nota_suma_total", "nota_clase_demostrativa", "nota_titulo", "nota_exp_laboral"]
for col in score_cols:
    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

if "cohort" not in df.columns:
    df["cohort"] = "new_p1"
if "initial_endowment" not in df.columns:
    df["initial_endowment"] = None

teacher_score_data = df.groupby("codigo_id")[score_cols].first().to_dict('index')
teacher_prefs = df.groupby("codigo_id")["puesto"].apply(list).to_dict()
capacities = df.groupby("puesto")["vacantes"].first().to_dict()
school_impact = df.groupby("puesto")["escuela_imp_social"].first().to_dict()

cohort_data = df.groupby("codigo_id")["cohort"].first().to_dict()
endowment_data = df.groupby("codigo_id")["initial_endowment"].first().to_dict()

schools = list(capacities.keys())
h2s_schools = {s for s, imp in school_impact.items() if imp == "SI"}

def get_tiebreaker(tid):
    scores = teacher_score_data.get(tid, {})
    return (
        -scores.get("nota_suma_total", 0),
        -scores.get("nota_clase_demostrativa", 0),
        -scores.get("nota_titulo", 0),
        -scores.get("nota_exp_laboral", 0)
    )

# ------------------------------------------------
# 2. MECHANISM 5: TOP TRADING CYCLES
# ------------------------------------------------

def top_trading_cycles(teachers_list, schools_list, capacities, teacher_prefs, endowment_t):
    I_rem = set(teachers_list)
    S_rem = set(schools_list)
    c_s = {s: int(capacities.get(s, 0)) for s in S_rem}
    
    for s in list(S_rem):
        if c_s[s] <= 0:
            S_rem.remove(s)
            
    pref_queues = {t: deque([s for s in teacher_prefs.get(t, [])]) for t in teachers_list}
    matching = {t: None for t in teachers_list}
    
    endowed_at = defaultdict(list)
    for t in teachers_list:
        if t in endowment_t:
            endowed_at[endowment_t[t]].append(t)
            
    while I_rem:
        t_points_to = {}
        for t in list(I_rem):
            while pref_queues[t] and pref_queues[t][0] not in S_rem:
                pref_queues[t].popleft()
            if pref_queues[t]:
                t_points_to[t] = pref_queues[t][0]
            else:
                t_points_to[t] = None
                
        s_points_to = {}
        for s in S_rem:
            valid_endowed = [t for t in endowed_at[s] if t in I_rem]
            if valid_endowed:
                s_points_to[s] = min(valid_endowed, key=get_tiebreaker)
            else:
                s_points_to[s] = min(I_rem, key=get_tiebreaker)
                
        visited = set()
        cycle_found = False
        
        for t in list(I_rem):
            if t_points_to[t] is None:
                I_rem.remove(t)
                visited.add(t)
        
        if not I_rem:
            break
            
        nodes_to_traverse = list(I_rem) + list(S_rem)
        
        for start_node in nodes_to_traverse:
            if start_node in visited:
                continue
                
            path = []
            curr = start_node
            
            while curr not in visited and curr in (I_rem | S_rem):
                path.append(curr)
                visited.add(curr)
                
                if curr in I_rem:
                    nxt = t_points_to.get(curr)
                else:
                    nxt = s_points_to.get(curr)
                    
                if nxt is None:
                    break
                    
                if nxt in path:
                    idx = path.index(nxt)
                    cycle = path[idx:]
                    schools_in_cycle = [n for n in cycle if n in S_rem]
                    teachers_in_cycle = [n for n in cycle if n in I_rem]
                    
                    for t in teachers_in_cycle:
                        s_target = t_points_to[t]
                        matching[t] = s_target
                        c_s[s_target] -= 1
                        I_rem.remove(t)
                        
                    for s in schools_in_cycle:
                        if c_s[s] <= 0:
                            S_rem.remove(s)
                            
                    cycle_found = True
                    break
                
                curr = nxt
                
            if cycle_found:
                break
                
    return matching

# ------------------------------------------------
# 3. RUN TWO-PERIOD MODEL
# ------------------------------------------------

print("--- PERIOD 1 ---")
teachers_p1 = [t for t, c in cohort_data.items() if c in ["tenured_p1", "new_p1"]]
endowment_p1 = {t: e for t, e in endowment_data.items() if t in teachers_p1 and pd.notna(e)}

matching_p1 = top_trading_cycles(
    teachers_list=teachers_p1,
    schools_list=schools,
    capacities=capacities,
    teacher_prefs=teacher_prefs,
    endowment_t=endowment_p1
)

print("--- PERIOD 2 ---")
new_p1_matched = [t for t in teachers_p1 if cohort_data.get(t) == "new_p1" and matching_p1.get(t) is not None]
new_p2_teachers = [t for t, c in cohort_data.items() if c == "new_p2"]
teachers_p2 = new_p1_matched + new_p2_teachers

endowment_p2 = {t: matching_p1[t] for t in new_p1_matched}

matching_p2 = top_trading_cycles(
    teachers_list=teachers_p2,
    schools_list=schools,
    capacities=capacities,
    teacher_prefs=teacher_prefs,
    endowment_t=endowment_p2
)

# ------------------------------------------------
# 4. EXPORT RESULTS
# ------------------------------------------------
print("Exporting results to da_results_mech5_ttc.csv")

all_participants = sorted(list(set(teachers_p1 + teachers_p2)))
results = []
for t in all_participants:
    res = {
        "codigo_id": t,
        "cohort": cohort_data.get(t),
        "p1_initial_endowment": endowment_p1.get(t) if t in teachers_p1 else None,
        "p1_assigned_school": matching_p1.get(t) if t in teachers_p1 else None,
        "p1_matched": 1 if (t in teachers_p1 and matching_p1.get(t) is not None) else 0,
        "p2_initial_endowment": endowment_p2.get(t) if t in teachers_p2 else None,
        "p2_assigned_school": matching_p2.get(t) if t in teachers_p2 else None,
        "p2_matched": 1 if (t in teachers_p2 and matching_p2.get(t) is not None) else 0
    }
    p1_sch = res["p1_assigned_school"]
    res["p1_h2s1"] = 1 if (pd.notna(p1_sch) and school_impact.get(p1_sch) == "SI") else 0
    
    p2_sch = res["p2_assigned_school"]
    res["p2_h2s1"] = 1 if (pd.notna(p2_sch) and school_impact.get(p2_sch) == "SI") else 0
    results.append(res)
    
res_df = pd.DataFrame(results)
res_df.to_csv("da_results_mech5_ttc.csv", index=False)
print("Complete.")
