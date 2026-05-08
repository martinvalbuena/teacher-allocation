# Dynamic Teacher Allocation Mechanisms

This repository contains five Python scripts implementing different dynamic, two-period teacher assignment mechanisms. These mechanisms are designed to allocate teachers to open school vacancies across two consecutive periods.

Crucially, these scripts model an environment where a teacher's placement in Period 1 becomes their *endowed tenure position* entering Period 2. The mechanisms test various ways of prioritizing tenured teachers, evaluating the trade-offs between efficiency, strategy-proofness, and equity—especially concerning prioritizing teachers who commit to "Hard-to-Staff" (H2S) schools.

## 1. The Five Mechanisms

Run any of the following Python scripts depending on the assignment logic you want to test. Each script operates independently.

*   **`1_endowment_respecting_da.py` ($\phi^{DA\omega}$)**
    Standard Deferred Acceptance (Gale-Shapley). Modifies school priorities so that teachers already tenured (endowed) at a specific school are given absolute top priority at *that specific school*. All other teachers are ranked according to standard tie-breaking scores.
*   **`2_tenured_lexicographic_da.py` ($\phi^{DAL}$)**
    Modifies school priorities so that *any* tenured teacher (regardless of where they are endowed) is given lexicographic priority over *any* new teacher.
*   **`3_hard_to_staff_lexicographic_da.py` ($\phi^{DAH}$)**
    A mechanism aimed at equity: gives absolute top priority across the system to teachers who are currently tenured at a **Hard-to-Staff** school, incentivizing high-quality teachers to take difficult postings in Period 1.
*   **`4_slot_for_turn.py` ($\phi^{T}$)**
    Implements the “You Request My House - I Get Your Turn” (YRMH-IGYT) queue logic. Teachers are processed strictly by their global priority score. When a teacher points to a slot owned by an unassigned tenured teacher, that tenured teacher jumps to the front of the queue. If a cycle of tenured teachers demanding each other's slots forms, the cycle is resolved and their trades execute immediately.
*   **`5_top_trading_cycles.py` ($\phi^{TTC}$)**
    The Top Trading Cycles algorithm. A cycle-resolution graph where remaining teachers point to their most preferred remaining schools, and schools point to their highest-priority endowed teachers (or the globally highest-priority remaining teacher if none are left). Cycles are traded continuously until all teachers are assigned or options are exhausted.

## 2. Input Data Structure (`teachers_prefs.csv`)

All 5 scripts read from the exact same input file named `teachers_prefs.csv`. The file requires the following structure:

### Required Variables
*   `codigo_id`: The unique identifier for the teacher.
*   `puesto`: The unique identifier for the school.
*   `prioridad`: The teacher's preference rank for the school (1 being the highest/most preferred).
*   `vacantes`: The *total* capacity of the school. (Note: Endowed/tenured teachers consume 1 unit of this capacity).
*   `escuela_imp_social`: A string (`"SI"` or `"NO"`) indicating if the school is categorized as Hard-to-Staff.

### Tie-Breaker Variables
When schools need to rank teachers with otherwise identical categorical priorities, they fall back on a strict hierarchical tie-breaker based on these scores (descending order of importance):
1.  `nota_suma_total`
2.  `nota_clase_demostrativa`
3.  `nota_titulo`
4.  `nota_exp_laboral`

### Two-Period Structure Variables
To dictate who enters the matching algorithm and when:
*   `cohort`: A string identifying the teacher's status. Must be one of:
    *   `"tenured_p1"`: Existing tenured teachers participating only in Period 1 to transfer.
    *   `"new_p1"`: Brand new applicants arriving in Period 1.
    *   `"new_p2"`: Brand new applicants arriving in Period 2.
*   `initial_endowment`: For `"tenured_p1"` cohort members, this specifies the `puesto` (School ID) they currently hold tenure at. For `"new_p1"` and `"new_p2"`, leave this blank/null.

*(Note: The scripts will automatically handle the promotion of `"new_p1"` teachers into Period 2 tenured teachers based on the Period 1 simulation results.)*

## 3. Output Data Structure

Depending on the mechanism executed, the script will export a tailored `.csv` file in your directory containing the tracking data for all participating teachers across both periods (e.g., `da_results_mech1_endowment_da.csv`).

Key variables inside the output include:
*   `codigo_id` & `cohort`: Identifying markers.
*   `p1_initial_endowment` / `p2_initial_endowment`: The school the teacher was endowed with at the start of that period’s simulation.
*   `p1_assigned_school` / `p2_assigned_school`: The school ID the teacher finalized a match with during that period.
*   `p1_matched` / `p2_matched`: Binary indicator (1 or 0) signifying whether the teacher matched in that period.
*   `p1_h2s1` / `p2_h2s1`: Binary indicator (1 or 0) signifying if the school the teacher was assigned to is considered a Hard-to-Staff school.

## 4. How to Use & Run

1.  Open your terminal or command prompt.
2.  Navigate to the directory containing the scripts and the `teachers_prefs.csv` file.
3.  Ensure you have `pandas` installed in your environment (`pip install pandas`).
4.  Execute the desired script via Python. For example:

    ```bash
    python 1_endowment_respecting_da.py
    ```

5.  The script will print real-time logs indicating it is processing Period 1, advancing to Period 2, and finalizing the export. Once complete, you can review the generated results CSV.
