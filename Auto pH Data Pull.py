import pandas as pd
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

# -----------------------
# BatchFrames extraction
# -----------------------

def extract_batch_frames(df, log):
    df.columns = df.columns.str.strip()
    time_col = df.columns[0]
    batch_col = df.columns[1]

    log(f"✅ Batch ID sheet: Time='{time_col}', Batch='{batch_col}'")

    df = df.dropna(subset=[time_col])
    df[time_col] = pd.to_datetime(df[time_col], errors='coerce')
    df = df.dropna(subset=[time_col])
    df = df.sort_values(time_col).reset_index(drop=True)

    log(f"✅ Cleaned Batch ID rows: {len(df)}")

    # Exclude Inactive and CIP
    df_valid = df[
        (df[batch_col] != 'Inactive') &
        (~df[batch_col].astype(str).str.contains('CIP', na=False))
    ].copy()

    if df_valid.empty:
        log("⚠️ No valid Batch entries (all Inactive or CIP).")
        return pd.DataFrame(columns=['BatchID', 'Start', 'End'])

    batch_frames = []
    unique_batches = df_valid[batch_col].dropna().unique()
    log(f"✅ Found {len(unique_batches)} unique Batch IDs.")

    for batch_id in unique_batches:
        batch_rows = df_valid[df_valid[batch_col] == batch_id].copy()
        batch_rows = batch_rows.dropna(subset=[time_col]).sort_values(time_col)

        if batch_rows.empty:
            log(f"⚠️ Skipping '{batch_id}' — no valid timestamps.")
            continue

        batch_start = batch_rows[time_col].iloc[0]
        batch_last = batch_rows[time_col].iloc[-1]

        # Find first timestamp AFTER last occurrence
        following = df[df[time_col] > batch_last]
        following = following.dropna(subset=[time_col])
        if not following.empty:
            batch_end = following[time_col].iloc[0]
        else:
            batch_end = batch_last

        batch_frames.append({
            'BatchID': batch_id,
            'Start': batch_start,
            'End': batch_end
        })

    result_df = pd.DataFrame(batch_frames)
    log(f"✅ Generated {len(result_df)} BatchFrames.")
    return result_df

# -----------------------
# PhaseFrames extraction
# -----------------------

def extract_phase_frames(batch_df, phase_df, log):
    time_col = phase_df.columns[0]
    value_col = phase_df.columns[1]

    # Clean time stamps
    phase_df = phase_df.dropna(subset=[time_col])
    phase_df[time_col] = pd.to_datetime(phase_df[time_col], errors='coerce')
    phase_df = phase_df.dropna(subset=[time_col])
    phase_df = phase_df.sort_values(time_col).reset_index(drop=True)

    log(f"✅ Cleaned Phase State rows: {len(phase_df)}")

    PHASES = ['PH_GEN_ELC_PROD', 'PH_GEN_ELC_CAL']
    phase_frames = []

    for _, batch in batch_df.iterrows():
        batch_id = str(batch['BatchID']).strip()
        start = batch['Start']
        end = batch['End']
        log(f"➡️ Processing BatchID: {batch_id} ({start} to {end})")

        # Filter Phase State window
        window = phase_df[
            (phase_df[time_col] >= start) &
            (phase_df[time_col] <= end)
        ].copy()

        if window.empty:
            log(f"⚠️ No Phase State data in BatchID {batch_id} window.")
            continue

        # Filter only rows that mention this batch ID
        window = window[
            window[value_col].str.contains(batch_id, case=False, na=False)
        ].copy()

        if window.empty:
            log(f"⚠️ No Phase State rows mentioning BatchID {batch_id}.")
            continue

        window = window.sort_values(time_col).reset_index(drop=True)

        for phase in PHASES:
            i = 0
            while i < len(window):
                val = str(window.iloc[i][value_col]).lower().replace(' ', '')
                if batch_id.lower() in val and phase.lower() in val and 'running' in val:
                    phase_start = window.iloc[i][time_col]
                    phase_end = None

                    for j in range(i+1, len(window)):
                        next_val = str(window.iloc[j][value_col]).lower().replace(' ', '')
                        if batch_id.lower() in next_val and phase.lower() in next_val and 'complete' in next_val:
                            phase_end = window.iloc[j][time_col]
                            break

                    if phase_end:
                        phase_frames.append({
                            'BatchID': batch_id,
                            'Phase': phase,
                            'PhaseStart': phase_start,
                            'PhaseEnd': phase_end
                        })
                        log(f"✅ Found {phase} for {batch_id}: {phase_start} to {phase_end}")
                        i = j
                    else:
                        log(f"⚠️ No Complete found for {phase} after Running in {batch_id}.")
                        i += 1
                else:
                    i += 1

    if not phase_frames:
        log("⚠️ No PhaseFrames detected.")
        return pd.DataFrame(columns=['BatchID', 'Phase', 'PhaseStart', 'PhaseEnd'])

    phase_frames_df = pd.DataFrame(phase_frames)
    log(f"✅ Total PhaseFrames: {len(phase_frames_df)}")
    return phase_frames_df

def extract_emstate_frames(phase_df, em_df, log):
    time_col = em_df.columns[0]
    value_col = em_df.columns[1]

    # Clean and prepare EM State sheet
    em_df = em_df.dropna(subset=[time_col])
    em_df[time_col] = pd.to_datetime(em_df[time_col], errors='coerce')
    em_df = em_df.dropna(subset=[time_col])
    em_df = em_df.sort_values(time_col).reset_index(drop=True)
    log(f"✅ Cleaned EM State rows: {len(em_df)}")

    emstate_frames = []

    for _, phase in phase_df.iterrows():
        batch_id = str(phase['BatchID']).strip()
        phase_name = phase['Phase']
        start = phase['PhaseStart']
        end = phase['PhaseEnd']

        log(f"➡️ Processing EM State for BatchID: {batch_id}, Phase: {phase_name} ({start} to {end})")

        window = em_df[
            (em_df[time_col] >= start) &
            (em_df[time_col] <= end)
        ].copy()

        if window.empty:
            log(f"⚠️ No EM State data in this phase window.")
            continue

        window = window.sort_values(time_col).reset_index(drop=True)

        i = 0
        while i < len(window):
            val = str(window.iloc[i][value_col]).strip().lower()
            if val == '3 point calibration':
                em_start = window.iloc[i][time_col]
                em_end = None

                for j in range(i+1, len(window)):
                    next_val = str(window.iloc[j][value_col]).strip().lower()
                    if next_val != '3 point calibration':
                        em_end = window.iloc[j][time_col]
                        break

                if em_end:
                    emstate_frames.append({
                        'BatchID': batch_id,
                        'Phase': phase_name,
                        'EMStateStart': em_start,
                        'EMStateEnd': em_end
                    })
                    log(f"✅ Found EM State for {batch_id}, {phase_name}: {em_start} to {em_end}")
                    i = j
                else:
                    log(f"⚠️ No end found for 3 Point Calibration in this window.")
                    i += 1
            else:
                i += 1

    if not emstate_frames:
        log("⚠️ No EMStateFrames detected.")
        return pd.DataFrame(columns=['BatchID', 'Phase', 'EMStateStart', 'EMStateEnd'])

    emstate_frames_df = pd.DataFrame(emstate_frames)
    log(f"✅ Total EMStateFrames: {len(emstate_frames_df)}")
    return emstate_frames_df

def extract_buffer_frames(emstate_df, buffer1_df, buffer2_df, buffer3_df, log):
    # Clean and prepare all buffer result sheets
    def clean_buffer(df, label):
        df = df.copy()
        df.columns = df.columns.str.strip()
        time_col = df.columns[0]
        value_col = df.columns[1]
        df = df.dropna(subset=[time_col])
        df[time_col] = pd.to_datetime(df[time_col], errors='coerce')
        df = df.dropna(subset=[time_col])
        df = df.sort_values(time_col).reset_index(drop=True)
        log(f"✅ Cleaned {label} rows: {len(df)}")
        return df, time_col, value_col

    buffer1_df, time1, val1 = clean_buffer(buffer1_df, "Buffer 1 Result")
    buffer2_df, time2, val2 = clean_buffer(buffer2_df, "Buffer 2 Result")
    buffer3_df, time3, val3 = clean_buffer(buffer3_df, "Buffer 3 Result")

    buffer_frames = []

    for _, em in emstate_df.iterrows():
        batch_id = str(em['BatchID']).strip()
        phase = em['Phase']
        em_start = em['EMStateStart']
        em_end = em['EMStateEnd']

        log(f"➡️ Processing BufferFrames for BatchID: {batch_id}, Phase: {phase} ({em_start} to {em_end})")

        # --- Buffer 1 ---
        buf1_window = buffer1_df[
            (buffer1_df[time1] >= em_start) &
            (buffer1_df[time1] <= em_end) &
            (buffer1_df[val1].str.upper().isin(['PASS', 'FAIL']))
        ].copy()

        if buf1_window.empty:
            log(f"⚠️ No Buffer 1 Result found for {batch_id}, {phase}.")
            continue

        buf1_end = buf1_window.iloc[0][time1]
        buf1_result = buf1_window.iloc[0][val1].upper()
        buffer_frames.append({
            'BatchID': batch_id,
            'Phase': phase,
            'Buffer': 1,
            'BufferStart': em_start,
            'BufferEnd': buf1_end,
            'Result': buf1_result
        })

        # --- Buffer 2 ---
        buf2_window = buffer2_df[
            (buffer2_df[time2] >= buf1_end) &
            (buffer2_df[time2] <= em_end) &
            (buffer2_df[val2].str.upper().isin(['PASS', 'FAIL']))
        ].copy()

        if buf2_window.empty:
            log(f"⚠️ No Buffer 2 Result found after Buffer 1 for {batch_id}, {phase}.")
            continue

        buf2_end = buf2_window.iloc[0][time2]
        buf2_result = buf2_window.iloc[0][val2].upper()
        buffer_frames.append({
            'BatchID': batch_id,
            'Phase': phase,
            'Buffer': 2,
            'BufferStart': buf1_end,
            'BufferEnd': buf2_end,
            'Result': buf2_result
        })

        # --- Buffer 3 ---
        buf3_window = buffer3_df[
            (buffer3_df[time3] >= buf2_end) &
            (buffer3_df[time3] <= em_end) &
            (buffer3_df[val3].str.upper().isin(['PASS', 'FAIL']))
        ].copy()

        if buf3_window.empty:
            log(f"⚠️ No Buffer 3 Result found after Buffer 2 for {batch_id}, {phase}.")
            continue

        buf3_end = buf3_window.iloc[0][time3]
        buf3_result = buf3_window.iloc[0][val3].upper()
        buffer_frames.append({
            'BatchID': batch_id,
            'Phase': phase,
            'Buffer': 3,
            'BufferStart': buf2_end,
            'BufferEnd': buf3_end,
            'Result': buf3_result
        })

        log(f"✅ Completed BufferFrames for {batch_id}, {phase}.")

    if not buffer_frames:
        log("⚠️ No BufferFrames detected.")
        return pd.DataFrame(columns=['BatchID', 'Phase', 'Buffer', 'BufferStart', 'BufferEnd', 'Result'])

    buffer_df = pd.DataFrame(buffer_frames)
    log(f"✅ Total BufferFrames: {len(buffer_df)}")
    return buffer_df

def analyze_buffer_stabilization_times_with_eventresult(
    buffer_frames,
    ph_df,
    ph_temp_df,
    buffer_temp_tables,
    log
):
    import numpy as np
    import pandas as pd

    # Clean and prepare pH and Temperature series
    def clean_series(df, label):
        df = df.copy()
        df.columns = df.columns.str.strip()
        time_col = df.columns[0]
        val_col = df.columns[1]
        df = df.dropna(subset=[time_col])
        df[time_col] = pd.to_datetime(df[time_col], errors='coerce')
        df = df.dropna(subset=[time_col])
        df = df.sort_values(time_col).reset_index(drop=True)
        log(f"✅ Cleaned {label} rows: {len(df)}")
        return df, time_col, val_col

    ph_df, ph_time_col, ph_val_col = clean_series(ph_df, "pH")
    ph_temp_df, temp_time_col, temp_val_col = clean_series(ph_temp_df, "pH Temperature")

    # Detect the Result column in BufferFrames
    result_col = None
    for col in buffer_frames.columns:
        cleaned = col.strip().lower().replace('/', '').replace(' ', '')
        if cleaned == 'result':
            result_col = col
            break

    if not result_col:
        log("⚠️ BufferFrames is missing a Result column! Defaulting to UNKNOWN.")
        buffer_frames['DetectedResultColumn'] = "UNKNOWN"
        result_col = 'DetectedResultColumn'

    results = []
    TOLERANCES = [0.05, 0.07, 0.10]

    for _, buf in buffer_frames.iterrows():
        batch_id = buf['BatchID']
        phase = buf['Phase']
        buffer_num = buf['Buffer']
        start = buf['BufferStart']
        end = buf['BufferEnd']
        buffer_event_result = buf[result_col]

        log(f"\n➡️ Analyzing Buffer {buffer_num} for {batch_id}, {phase} ({start} to {end})")

        # Filter pH readings in Buffer window
        ph_window = ph_df[(ph_df[ph_time_col] >= start) & (ph_df[ph_time_col] <= end)].copy()
        temp_window = ph_temp_df.copy()

        if ph_window.empty or temp_window.empty:
            log(f"⚠️ No pH or Temperature data for Buffer {buffer_num}.")
            for tol in TOLERANCES:
                results.append({
                    'BatchID': batch_id,
                    'Phase': phase,
                    'Buffer': buffer_num,
                    'BufferStart': start,
                    'BufferEnd': end,
                    'Tolerance': tol,
                    'StabilizationTime': "Out of Range",
                    'BufferEventResult': buffer_event_result,
                    'Last_pH': None,
                    'Last_Temperature': None,
                    'TwoMinute_pH': None,
                    'TwoMinute_Temperature': None
                })
            continue

        ph_window = ph_window.sort_values(ph_time_col).reset_index(drop=True)
        temp_window = temp_window.sort_values(temp_time_col).reset_index(drop=True)

        # Get Temperature Table for this buffer
        temp_table = buffer_temp_tables.get(buffer_num)
        if temp_table is None or temp_table.empty:
            log(f"⚠️ No Temperature Table for Buffer {buffer_num}.")
            for tol in TOLERANCES:
                results.append({
                    'BatchID': batch_id,
                    'Phase': phase,
                    'Buffer': buffer_num,
                    'BufferStart': start,
                    'BufferEnd': end,
                    'Tolerance': tol,
                    'StabilizationTime': "Out of Range",
                    'BufferEventResult': buffer_event_result,
                    'Last_pH': None,
                    'Last_Temperature': None,
                    'TwoMinute_pH': None,
                    'TwoMinute_Temperature': None
                })
            continue

        # Clean Temperature Table
        temp_table = temp_table.copy()
        temp_table.columns = temp_table.columns.str.strip().str.lower()
        temp_table = temp_table.dropna(subset=['ph', 'temperature min', 'temperature max'])
        temp_table = temp_table.sort_values(['temperature min']).reset_index(drop=True)

        # 🟣 Get Last pH and its closest Temperature
        last_ph_time = ph_window[ph_time_col].iloc[-1]
        last_ph_value = ph_window[ph_val_col].iloc[-1]
        time_diffs = np.abs((temp_window[temp_time_col] - last_ph_time).dt.total_seconds())
        closest_idx = time_diffs.idxmin()
        last_temp_value = temp_window.loc[closest_idx, temp_val_col]

        log(f"\n🟣 Last pH Reading: {last_ph_value:.5f} at {last_ph_time}")
        log(f"🟣 Closest Temperature to Last pH: {last_temp_value:.2f}")

        # 🟣 Get pH and Temperature at 2 minutes into buffer
        two_min_time = start + pd.Timedelta(minutes=2)
        log(f"🟣 Evaluating TwoMinute Time: {two_min_time}")

        # Closest pH at 2 minutes
        ph_diffs_2min = np.abs((ph_window[ph_time_col] - two_min_time).dt.total_seconds())
        two_min_ph_value = ph_window.loc[ph_diffs_2min.idxmin(), ph_val_col]

        # Closest Temperature at 2 minutes
        temp_diffs_2min = np.abs((temp_window[temp_time_col] - two_min_time).dt.total_seconds())
        two_min_temp_value = temp_window.loc[temp_diffs_2min.idxmin(), temp_val_col]

        log(f"🟣 TwoMinute_pH: {two_min_ph_value:.5f}")
        log(f"🟣 TwoMinute_Temperature: {two_min_temp_value:.2f}")

        for tol in TOLERANCES:
            log(f"\n🔎 Checking Tolerance ±{tol}")

            stabilization_time = None

            # Check all pH readings in order
            for i, ph_row in ph_window.iterrows():
                ph_time = ph_row[ph_time_col]
                ph_value = ph_row[ph_val_col]

                # Find closest temperature reading
                time_diffs = np.abs((temp_window[temp_time_col] - ph_time).dt.total_seconds())
                closest_idx = time_diffs.idxmin()
                closest_temp = temp_window.loc[closest_idx, temp_val_col]
                closest_temp_time = temp_window.loc[closest_idx, temp_time_col]

                log(f"📌 pH {ph_value:.5f} at {ph_time} → Closest Temp {closest_temp:.2f} at {closest_temp_time}")

                # Check in Temperature Table
                temp_matches = temp_table[
                    (temp_table['temperature min'] <= closest_temp) &
                    (closest_temp <= temp_table['temperature max'])
                ]

                if temp_matches.empty:
                    log(f"   ➜ Temp {closest_temp:.2f} not in any range in Temperature Table.")
                    continue

                match_found = False
                for _, ref in temp_matches.iterrows():
                    target_ph = ref['ph']
                    lower_bound = target_ph - tol
                    upper_bound = target_ph + tol

                    if lower_bound <= ph_value <= upper_bound:
                        stabilization_time = (ph_time - start).total_seconds()
                        log(f"   ✅ MATCH: pH={ph_value:.5f} in [{lower_bound:.2f}, {upper_bound:.2f}] (target={target_ph:.2f} ±{tol})")
                        match_found = True
                        break
                if match_found:
                    break

            # Append final result
            if stabilization_time is not None:
                results.append({
                    'BatchID': batch_id,
                    'Phase': phase,
                    'Buffer': buffer_num,
                    'BufferStart': start,
                    'BufferEnd': end,
                    'Tolerance': tol,
                    'StabilizationTime': int(round(stabilization_time)),
                    'BufferEventResult': buffer_event_result,
                    'Last_pH': float(round(last_ph_value, 5)),
                    'Last_Temperature': float(round(last_temp_value, 2)),
                    'TwoMinute_pH': float(round(two_min_ph_value, 5)),
                    'TwoMinute_Temperature': float(round(two_min_temp_value, 2))
                })
            else:
                results.append({
                    'BatchID': batch_id,
                    'Phase': phase,
                    'Buffer': buffer_num,
                    'BufferStart': start,
                    'BufferEnd': end,
                    'Tolerance': tol,
                    'StabilizationTime': "Out of Range",
                    'BufferEventResult': buffer_event_result,
                    'Last_pH': float(round(last_ph_value, 5)),
                    'Last_Temperature': float(round(last_temp_value, 2)),
                    'TwoMinute_pH': float(round(two_min_ph_value, 5)),
                    'TwoMinute_Temperature': float(round(two_min_temp_value, 2))
                })

    if not results:
        log("⚠️ No Buffer results generated.")
        return pd.DataFrame(columns=[
            'BatchID', 'Phase', 'Buffer', 'BufferStart', 'BufferEnd', 'Tolerance',
            'StabilizationTime', 'BufferEventResult', 'Last_pH', 'Last_Temperature',
            'TwoMinute_pH', 'TwoMinute_Temperature'
        ])

    final_df = pd.DataFrame(results)
    log(f"\n✅ Total Buffer results: {len(final_df)}")
    return final_df


# -----------------------
# GUI
# -----------------------

class App:
    def __init__(self, master):
        self.master = master
        master.title("🧪 Event Frame Builder (Batch + Phase)")

        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()

        tk.Label(master, text="Input File:").grid(row=0, column=0, sticky="e")
        tk.Entry(master, textvariable=self.input_path, width=50).grid(row=0, column=1)
        tk.Button(master, text="Browse", command=self.select_input_file).grid(row=0, column=2)

        tk.Label(master, text="Output File:").grid(row=1, column=0, sticky="e")
        tk.Entry(master, textvariable=self.output_path, width=50).grid(row=1, column=1)
        tk.Button(master, text="Browse", command=self.select_output_file).grid(row=1, column=2)

        tk.Button(master, text="✅ Generate All Event Frames", command=self.run_all).grid(row=2, column=1, pady=10)

        self.log_area = scrolledtext.ScrolledText(master, width=80, height=20)
        self.log_area.grid(row=3, column=0, columnspan=3, padx=10, pady=10)

    def log(self, text):
        self.log_area.insert(tk.END, text + "\n")
        self.log_area.see(tk.END)
        self.master.update()

    def select_input_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("Excel Files", "*.xlsx")])
        if file_path:
            self.input_path.set(file_path)

    def select_output_file(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel Files", "*.xlsx")])
        if file_path:
            self.output_path.set(file_path)

    def run_all(self):
        in_path = self.input_path.get()
        out_path = self.output_path.get()
        if not in_path or not out_path:
            messagebox.showerror("Error", "Please select both input and output file paths.")
            return
        try:
            self.log("🔎 Reading Batch ID sheet...")
            batch_id_sheet = pd.read_excel(in_path, sheet_name='Batch ID')
            batch_frames = extract_batch_frames(batch_id_sheet, self.log)

            self.log("🔎 Reading Phase State sheet...")
            phase_state_sheet = pd.read_excel(in_path, sheet_name='Phase State')
            phase_frames = extract_phase_frames(batch_frames, phase_state_sheet, self.log)

            self.log("🔎 Reading EM State sheet...")
            em_state_sheet = pd.read_excel(in_path, sheet_name='EM State')
            emstate_frames = extract_emstate_frames(phase_frames, em_state_sheet, self.log)

            self.log("🔎 Reading Buffer Result sheets...")
            buffer1_result = pd.read_excel(in_path, sheet_name='Buffer 1 Result')
            buffer2_result = pd.read_excel(in_path, sheet_name='Buffer 2 Result')
            buffer3_result = pd.read_excel(in_path, sheet_name='Buffer 3 Result')
            buffer_frames = extract_buffer_frames(emstate_frames, buffer1_result, buffer2_result, buffer3_result, self.log)

            self.log("🔎 Reading pH and Temperature sheets...")
            ph_sheet = pd.read_excel(in_path, sheet_name='pH')
            ph_temp_sheet = pd.read_excel(in_path, sheet_name='pH Temperature')

            self.log("🔎 Reading Buffer Temperature Tables...")
            buffer1_temp_table = pd.read_excel(in_path, sheet_name='Buffer 1 Temperature Table')
            buffer2_temp_table = pd.read_excel(in_path, sheet_name='Buffer 2 Temperature Table')
            buffer3_temp_table = pd.read_excel(in_path, sheet_name='Buffer 3 Temperature Table')
            buffer_temp_tables = {
                1: buffer1_temp_table,
                2: buffer2_temp_table,
                3: buffer3_temp_table
            }

            buffer_stabilization = analyze_buffer_stabilization_times_with_eventresult(
                buffer_frames, ph_sheet, ph_temp_sheet, buffer_temp_tables, self.log
            )

            self.log("💾 Saving all results...")
            with pd.ExcelWriter(out_path) as writer:
                batch_frames.to_excel(writer, sheet_name='BatchFrames', index=False)
                phase_frames.to_excel(writer, sheet_name='PhaseFrames', index=False)
                emstate_frames.to_excel(writer, sheet_name='EMStateFrames', index=False)
                buffer_frames.to_excel(writer, sheet_name='BufferFrames', index=False)
                buffer_stabilization.to_excel(writer, sheet_name='BufferStabilization', index=False)

            self.log(f"✅ All event frames and analysis saved to: {out_path}")
            messagebox.showinfo("✅ Success", f"All event frames and analysis saved to {out_path}")

        except Exception as e:
            messagebox.showerror("Error", str(e))



# -----------------------
# Run App
# -----------------------

if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
