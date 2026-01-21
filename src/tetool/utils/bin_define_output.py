import re
import pandas as pd
from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Alignment
from openpyxl.utils.dataframe import dataframe_to_rows
from tkinter import Tk, filedialog
import os

# 1. 跳出檔案選擇視窗
root = Tk()
root.withdraw()
file_path = filedialog.askopenfilename(
    title="請選擇 SPEC txt 檔案",
    filetypes=[("Text Files", "*.txt")],
    initialdir=os.getcwd()
)
if not file_path:
    print("未選擇檔案，程式結束。")
    exit()

file_name = os.path.basename(file_path)
base_name = os.path.splitext(file_name)[0]
excel_name = f"{base_name}_BIN_TABLE.xlsx"

# 2. 解析 txt 檔案
with open(file_path, "r", encoding="utf-8") as f:
    lines = f.readlines()

pattern = r"if\(CPN==(\d)\)\{\s*(.*?)\s*\}"
entries = defaultdict(list)
bin_map = dict()

for line in lines:
    matches = re.findall(pattern, line)
    for cpn, content in matches:
        pairs = re.findall(r"(\w+)\s*=\s*([\w\d_]+)", content)
        for bin_name, value in pairs:
            entries[int(cpn)].append((bin_name, value))
            if value.isdigit():
                val = int(value)
                if 0 <= val <= 255:
                    bin_map[val] = bin_name

# 處理多行區塊
current_cpn = None
for line in lines:
    line = line.strip()
    if line.startswith("if(CPN=="):
        match = re.match(r"if\(CPN==(\d)\)\{", line)
        if match:
            current_cpn = match.group(1)
            if int(current_cpn) not in entries:
                entries[int(current_cpn)] = []
    elif line == "}":
        current_cpn = None
    elif current_cpn:
        pairs = re.findall(r"(\w+)\s*=\s*([\w\d_]+)", line)
        for bin_name, value in pairs:
            entries[int(current_cpn)].append((bin_name, value))
            if value.isdigit():
                val = int(value)
                if 0 <= val <= 255:
                    bin_map[val] = "CP" + current_cpn + "_" + bin_name

# 固定幾組
fixed_entries = {
    58: "CB_BUMP_FAIL",
    59: "HIMAX_CM_BUMP_FAIL",
    61: "CM KEEP CPN SAME PASS",
    62: "CM KEEP BIN",
    63: "CM KEEP BIN",
    126: "AUF FAIL"
}
bin_map.update(fixed_entries)

# 3. 主表格（每個 CPN 一組欄位）
cpn_dfs = []
all_values = []
for cpn in sorted(entries.keys()):
    df = pd.DataFrame(entries[cpn], columns=[f"CP{cpn}_BIN_NAME", f"CP{cpn}_VALUE"])
    cpn_dfs.append(df)
    all_values.extend([(cpn, bin_name, value) for bin_name, value in entries[cpn]])

max_rows = max(df.shape[0] for df in cpn_dfs)
for i, df in enumerate(cpn_dfs):
    if df.shape[0] < max_rows:
        cpn_dfs[i] = df.reindex(range(max_rows))

combined_df = pd.concat(cpn_dfs, axis=1)

# 4. 找出重複的 VALUE
value_counts = defaultdict(list)
for cpn, bin_name, value in all_values:
    value_counts[value].append((cpn, bin_name))
duplicates = {val: locs for val, locs in value_counts.items() if len(locs) > 1}

# 5. 輸出到 Excel
wb = Workbook()
ws_main = wb.active
ws_main.title = "BIN Table"

for r_idx, row in enumerate(dataframe_to_rows(combined_df, index=False, header=True), 1):
    for c_idx, value in enumerate(row, 1):
        cell = ws_main.cell(row=r_idx, column=c_idx, value=value)
        if r_idx > 1 and isinstance(value, str) and value in duplicates:
            cell.fill = PatternFill(start_color="FF9999", end_color="FF9999", fill_type="solid")

# 6. Duplicates sheet
ws_dup = wb.create_sheet(title="Duplicates")
ws_dup.append(["VALUE", "CPN", "BIN_NAME"])
for val, locs in duplicates.items():
    for cpn, bin_name in locs:
        ws_dup.append([val, cpn, bin_name])

# 7. BIN Map sheet（A欄為 VALUE 0~255，B欄為對應 BIN NAME）
ws_map = wb.create_sheet(title="BIN Map")
ws_map.append(["VALUE", "BIN_NAME"])
for i in range(256):
    bin_name = bin_map.get(i, "")
    ws_map.append([i, bin_name])

wb.save(excel_name)
print(f"已完成！Excel 檔案：{excel_name}")
