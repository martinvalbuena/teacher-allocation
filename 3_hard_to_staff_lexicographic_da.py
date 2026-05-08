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
# 2. MECHANISM 3: HARD-TO-STAFF-LEXICOGRAPHIC DA
# ------------------------------------------------
# Priority given to teachers endowed at an H2S school over all others.

def rank_key_H(s, t, endowment_t, h2s_schools):
    curr_endowment = endowment_t.get(t)
    is_h2s = (curr_endowment in h2s_schools)
    type_rank = 0 if is_h2s else 1
    scores = get_tiebreaker(t)
    return (type_rank, scores[0], scores[1], scores[2], scores[3])

def deferred_acceptance(teachers_list, schools_list, capacities, teacher_prefs, rank_key_func):
    pref_queues = {t: deque([s for s in teacher_prefs.get(t, []) if s in schools_list]) for t in teachers_list}
    held = {s: [] for s in schools_list}
    free_teachers = set(teachers_list)

    while free_teachers:
        proposals = defaultdict(list)
        for t in list(free_teachers):
            if not pref_queues[t]:
                free_teachers.remove(t)
                continue
            s = pref_queues[t].popleft()
            proposals[s].append(t)
            free_teachers.remove(t)

        for s, proposers in proposals.items():
            pool = held[s] + proposers
            pool_sorted = sorted(pool, key=lambda x: rank_key_func(s, x))
            cap = int(capacities[s])
            new_held = pool_sorted[:cap]
            rejected = [x for x in pool if x not in new_held]
            held[s] = new_held
            for r in rejected:
                if pref_queues[r]:
                    free_teachers.add(r)

    matching = {t: None for t in teachers_list}
    for s, tlist in held.items():
        for t in tlist:
            matching[t] = s
    return matching

# ------------------------------------------------
# 3. RUN TWO-PERIOD MODEL
# ------------------------------------------------

print("--- PERIOD 1 ---")
teachers_p1 = [t for t, c in cohort_data.items() if c in ["tenured_p1", "new_p1"]]
endowment_p1 = {t: e for t, e in endowment_data.items() if t in teachers_p1 and pd.notna(e)}

matching_p1 = deferred_acceptance(
    teachers_list=teachers_p1,
    schools_list=schools,
    capacities=capacities,
    teacher_prefs=teacher_prefs,
    rank_key_func=lambda s, t: rank_key_H(s, t, endowment_p1, h2s_schools)
)

print("--- PERIOD 2 ---")
new_p1_matched = [t for t in teachers_p1 if cohort_data.get(t) == "new_p1" and matching_p1.get(t) is not None]
new_p2_teachers = [t for t, c in cohort_data.items() if c == "new_p2"]
teachers_p2 = new_p1_matched + new_p2_teachers

endowment_p2 = {t: matching_p1[t] for t in new_p1_matched}

matching_p2 = deferred_acceptance(
    teachers_list=teachers_p2,
    schools_list=schools,
    capacities=capacities,
    teacher_prefs=teacher_prefs,
    rank_key_func=lambda s, t: rank_key_H(s, t, endowment_p2, h2s_schools)
)

# ------------------------------------------------
# 4. EXPORT RESULTS
# ------------------------------------------------
print("Exporting results to da_results_mech3_h2s_lex_da.csv")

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
res_df.to_csv("da_results_mech3_h2s_lex_da.csv", index=False)
print("Complete.")
