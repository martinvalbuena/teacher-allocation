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
# 2. MECHANISM 4: SLOT-FOR-TURN (YRMH-IGYT)
# ------------------------------------------------

def slot_for_turn(teachers_list, schools_list, capacities, teacher_prefs, endowment_t):
    Q = sorted(teachers_list, key=lambda t: get_tiebreaker(t))
    matching = {t: None for t in teachers_list}
    
    tenured_by_school = defaultdict(list)
    for t in teachers_list:
        if t in endowment_t:
            s_endow = endowment_t[t]
            if s_endow in schools_list:
                tenured_by_school[s_endow].append(t)
                
    unowned_slots = {}
    for s in schools_list:
        cap = int(capacities.get(s, 0))
        owned = len(tenured_by_school[s])
        unowned_slots[s] = cap - owned

    free_tenured_by_school = {s: deque(tenured_by_school[s]) for s in schools_list}
    assigned = set()
    pref_queues = {t: deque([s for s in teacher_prefs.get(t, []) if s in schools_list]) for t in teachers_list}

    def get_top_school(t):
        q = pref_queues[t]
        while q:
            s = q[0]
            if unowned_slots[s] > 0:
                return s
            while free_tenured_by_school[s] and free_tenured_by_school[s][0] in assigned:
                free_tenured_by_school[s].popleft()
            if free_tenured_by_school[s]:
                return s
            q.popleft()
        return None

    while Q:
        curr_teacher = Q[0]
        if curr_teacher in assigned:
            Q.pop(0)
            continue
            
        path = [curr_teacher]
        while path:
            t_node = path[-1]
            s = get_top_school(t_node)
            
            if s is None:
                assigned.add(t_node)
                path.pop()
                if t_node in endowment_t:
                    old_s = endowment_t[t_node]
                    unowned_slots[old_s] += 1
                continue
                
            if unowned_slots[s] > 0:
                matching[t_node] = s
                assigned.add(t_node)
                unowned_slots[s] -= 1
                path.pop()
                if t_node in endowment_t:
                    old_s = endowment_t[t_node]
                    unowned_slots[old_s] += 1
            else:
                w = free_tenured_by_school[s][0]
                if w in path:
                    idx = path.index(w)
                    cycle = path[idx:]
                    for c_t in cycle:
                        c_s = get_top_school(c_t)
                        matching[c_t] = c_s
                        assigned.add(c_t)
                    path = path[:idx]
                else:
                    path.append(w)
                    
    return matching

# ------------------------------------------------
# 3. RUN TWO-PERIOD MODEL
# ------------------------------------------------

print("--- PERIOD 1 ---")
teachers_p1 = [t for t, c in cohort_data.items() if c in ["tenured_p1", "new_p1"]]
endowment_p1 = {t: e for t, e in endowment_data.items() if t in teachers_p1 and pd.notna(e)}

matching_p1 = slot_for_turn(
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

matching_p2 = slot_for_turn(
    teachers_list=teachers_p2,
    schools_list=schools,
    capacities=capacities,
    teacher_prefs=teacher_prefs,
    endowment_t=endowment_p2
)

# ------------------------------------------------
# 4. EXPORT RESULTS
# ------------------------------------------------
print("Exporting results to da_results_mech4_slot_for_turn.csv")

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
res_df.to_csv("da_results_mech4_slot_for_turn.csv", index=False)
print("Complete.")
