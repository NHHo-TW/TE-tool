# -*- coding: utf-8 -*-
"""
Created on Wed May 14 10:16:37 2025

@author: 904462

Version History:
    
1.0.0:
    - 完成 bin_summary sheet 的定義，但只先針對頎邦的 map
    - 完成 map 自動讀取 (頎邦規則，南茂應該適用，京元不適用)
    - map 比對輸出完成
    
"""
import os
import sys
import pandas as pd
import re
import openpyxl
from openpyxl.utils import get_column_letter, column_index_from_string
from openpyxl.styles import Font
from collections import defaultdict

from tetool.config.logging import setup_logger
logger = setup_logger(
                name = "MapAnalysis",
                log_file = "app.log",
                #level = "DEBUG"
            )

class MapAnalysis():
    def __init__(self, **kwargs):
        self.golden_path = kwargs.get('golden_path', "")
        self.overlap_path = kwargs.get('overlap_path', [])
        self.corr_result = defaultdict(list)
        self.map_info = defaultdict(list)
        
        self.read_bin_summary(self.golden_path)
        for i, file in enumerate(self.overlap_path):
            self.read_bin_summary(file)
    
    def read_bin_summary(self, excel_file):
        """
        讀取Excel文件中的Bin_Summary表格，並提取關鍵信息
        """
        try:
            # 指定讀取特定的sheet
            df = pd.read_excel(excel_file, sheet_name='Bin_Summary')
            # 提取重要信息
            summary_info = {
                (excel_file, 'Test_Side')   : df.iloc[0, 2],
                (excel_file, 'Lot_No')      : df.iloc[1, 5],
                (excel_file, 'Total_Tested'): df.iloc[2, 2],
                (excel_file, 'Pass_Dice')   : df.iloc[2, 5],
                (excel_file, 'Yield')       : df.iloc[2, 8],
                (excel_file, 'Fail_Dice')   : df.iloc[2, 10],
                (excel_file, 'Program')     : df.iloc[0, 5],
                (excel_file, 'Tester')      : df.iloc[0, 8],
                (excel_file, 'Probe_Card')  : df.iloc[0, 10]
            }
            self.map_info.update(summary_info)

            # 尋找含有"LotID-waferID"和"Average"的行
            lotid_row = None
            wafer_data = []
            average_row = None
            for i in range(len(df)):
                if str(df.iloc[i, 0]).strip() == "LotID-waferID":
                    lotid_row = i
                elif str(df.iloc[i, 0]).strip() == "Average":
                    average_row = i
                    break
            if lotid_row is None or average_row is None:
                raise ValueError("無法找到晶圓資料的起始行或Average行")
                
            # 取得欄位名稱
            column_names = [str(df.iloc[lotid_row, j]).strip() for j in range(df.shape[1])]
            
            # 讀取所有晶圓資料
            for i in range(lotid_row + 1, average_row):
                # 檢查此行是否有資料
                if pd.notna(df.iloc[i, 0]) and str(df.iloc[i, 0]).strip():
                    wafer_id = str(df.iloc[i, 0])
                    wafer_yield = str(df.iloc[i, 1])
                
                    # 讀取bin資料 (C00, C01, C02...)
                    bin_data = {}
                    for j in range(2, min(df.shape[1], 15)):  # 限制欄位範圍
                        if j < len(column_names) and column_names[j].startswith('C'):
                            bin_name = column_names[j]
                            bin_value = df.iloc[i, j]
                            bin_data[bin_name] = bin_value
                
                    wafer_info = {
                        'WaferID': wafer_id,
                        'Yield': wafer_yield,
                        'Bin_Data': bin_data
                    }
                    wafer_data.append(wafer_info)
        
            # 讀取Average行資料
            average_data = {
                'Yield': str(df.iloc[average_row, 1])
            }
            # 讀取Average行的bin資料
            average_bins = {}
            for j in range(2, min(df.shape[1], 15)):
                if j < len(column_names) and column_names[j].startswith('C'):
                    bin_name = column_names[j]
                    bin_value = df.iloc[average_row, j]
                    average_bins[bin_name] = bin_value

            average_data['Bin_Data'] = average_bins

        except Exception as e:
            logger.error(f"讀取Excel時發生錯誤: {e}")

    def map_load(self, file, **kwargs):
        #self.OSAT = kwargs.get('OSAT', "")
        test_side = self.map_info[(file, 'Test_Side')]
        if test_side == "":
            print("Please specify which OSAT whether the map from")
        elif test_side == "ChipBond":
            self.map_rule_CB(file)
    
    def map_rule_CB(self, file, sheet_index=1):
        # 用來對應頎邦的 map
        workbook = openpyxl.load_workbook(file, data_only=True)
        sheets = workbook.sheetnames
        if sheet_index < len(sheets):
            sheet_name = sheets[sheet_index]
            sheet = workbook[sheet_name]
        else:
            raise IndexError(f"Sheet index {sheet_index} out of range. Total sheets: {len(sheets)}")
    
        direction_info = sheet['E2'].value
        if 'Notch Right' in str(direction_info):
            direction = "right"
        elif 'Notch Down' in str(direction_info):
            direction = "down"
            
        # 從 F5 開始處理資料
        start_row = 5
        start_col = column_index_from_string('F')
    
        data_dict = {}
        
        # 尋找資料範圍
        max_row = sheet.max_row
        max_col = sheet.max_column
        
        # 首先掃描資料區域，找出實際的數據範圍
        data_rows = []
        data_cols = []
        
        for row in range(start_row, max_row + 1):
            row_has_data = False
            for col in range(start_col, max_col + 1):
                if sheet.cell(row=row, column=col).value is not None:
                    row_has_data = True
                    if col not in data_cols:
                        data_cols.append(col)
            if row_has_data:
                data_rows.append(row)
        
        # 找到實際資料的邊界
        min_row = min(data_rows)
        max_row = max(data_rows)
        min_col = min(data_cols)
        max_col = max(data_cols)
        
        # 儲存所有出現的 X 和 Y 值，以便確定 DataFrame 的尺寸
        all_x_values = set()
        all_y_values = set()
        
        # 處理資料並儲存到字典
        if direction == "right":
            # Y軸向右遞增 (column)，X軸從大到小 (row)
            # 找出最大 X 值 (對應 min_row)
            max_x_value = max_row - min_row + 1
        
            for row in range(min_row, max_row + 1):
                for col in range(min_col, max_col + 1):
                    cell_value = sheet.cell(row=row, column=col).value
                    if cell_value is not None:
                        # X 座標從大到小 (最上面的 row 對應最大的 X)
                        x = max_x_value - (row - min_row) - 1 # 從 0 開始
                        # Y 座標從小到大 (最左邊的 column 對應 Y=0)
                        y = col - min_col
                    
                        # 將資料存入字典
                        key = f"{x},{y}"
                        data_dict[key] = cell_value
                        
                        # 記錄所有出現的 X 和 Y 值
                        all_x_values.add(x)
                        all_y_values.add(y)
        elif direction == "down":
            # 預設情況 - 按照原邏輯處理
            for row in range(min_row, max_row + 1):
                for col in range(min_col, max_col + 1):
                    cell_value = sheet.cell(row=row, column=col).value
                    if cell_value is not None:
                        x = col - min_col
                        y = row - min_row
                    
                        key = f"{x},{y}"
                        data_dict[key] = cell_value
                        
                        # 記錄所有出現的 X 和 Y 值
                        all_x_values.add(x)
                        all_y_values.add(y)
        else:
            logger.warning(f"No direction rule for CB {direction}")
        
        # 將 data_dict 轉換為 DataFrame
        # 首先創建一個空的 DataFrame，行為 X 值，列為 Y 值
        df = pd.DataFrame(index=sorted(all_y_values), columns=sorted(all_x_values))
        # 填充 DataFrame
        for key, value in data_dict.items():
            x, y = map(int, key.split(','))
            df.at[y, x] = value
        
        map_info = {
            (file, 'Map')   : df
        }
        self.map_info.update(map_info)
    
    def correlation_map_build(self, **kwargs):
        """
        將全部 DataFrame 中相同座標的資料進行串接
        
        Parameters:
            separator:    str - 串接時使用的分隔符，預設為 '_'
            fillna_value: str - 用於填充 NaN 值的字串，預設為空字串
            
        Returns:
            疊加好的 correlation map
        """
        separator = kwargs.get('separator', '/')
        fillna_value = kwargs.get('fillna_value', '')
        
        df = self.map_info[(self.golden_path, 'Map')]
        df_corr = df.copy()
        for i, file in enumerate(self.overlap_path):
            df_overlap = self.map_info[(file, 'Map')]
    
            # 確保兩個 DataFrame 有相同的索引和列
            # 取得所有可能的索引和列的聯集
            all_index = df_corr.index.union(df_overlap.index)
            all_columns = df_corr.columns.union(df_overlap.columns)
            
            # 重新索引兩個 DataFrame，確保它們有相同的形狀
            df_corr_reindexed = df_corr.reindex(index=all_index, columns=all_columns)
            df_overlap_reindexed = df_overlap.reindex(index=all_index, columns=all_columns)
            
            # 將 NaN 值替換為指定的填充值
            df_corr_filled = df_corr_reindexed.fillna(fillna_value).astype(str)
            df_overlap_filled = df_overlap_reindexed.fillna(fillna_value).astype(str)
            
            # 進行字串串接
            df_corr = df_corr_filled + separator + df_overlap_filled
            
        self.corr_result['Map'] = df_corr.astype(str)
        
        self.corr_result['Map'].to_csv('correlation_map.csv', index=True)
                        
    def correlation(self, file):
        self.result = defaultdict(lambda: defaultdict(list))
        
        df_raw = pd.read_csv(file, header=None)
        
        # 取座標
        x_coords = df_raw.iloc[0, 2:].tolist()
        
        # 取資料
        for row_idx in range(2, df_raw.shape[0]):
            y = int(df_raw.iloc[row_idx, 0]) # 第 1 欄也是座標
            for col_idx in range(2, df_raw.shape[1]):
                x = int(x_coords[col_idx - 2])
                raw = df_raw.iloc[row_idx, col_idx]
                if pd.isna(raw) or '.' in str(raw) or str(raw).strip() == '':
                    continue
                try:
                    parts = list(map(int, raw.split('/')))
                    if len(parts) < 2:
                        continue
                    golden = parts[0]
                    others = parts[1:]
                    
                    # 開始比對
                    match_list = [val == golden for val in others]
                    self.result[(x, y)] = {
                        'match': any(match_list),
                        'compare': raw
                        }
                except:
                    continue
        mismatch_results = {key: value for key, value in self.result.items() if value['match'] is False}
        df_false = pd.DataFrame(mismatch_results).T
        df_false = df_false.iloc[::-1].reset_index(drop=False)
        
        # 取得欄位名稱列表（list）
        columns = df_false.columns.tolist()
        columns[0] = 'X'  # 注意索引從0開始
        columns[1] = 'Y'
        df_false.columns = columns
        
        # 使用 ExcelWriter 同時寫入多個 sheet
        with pd.ExcelWriter("test_output.xlsx", engine='openpyxl') as writer:
            font = Font(name='Consolas', size=11, bold=False, color='000000')  # 自訂字體
            
            # 寫入原始資料
            df_raw.to_excel(writer, sheet_name='CompareMap', index=False, header=False)
            worksheet = writer.sheets['CompareMap']
            self.auto_adjust_column_width(df_raw, worksheet)
            
            # 寫入 false_results
            df_false.to_excel(writer, sheet_name='CompareResults', index=True)
            #worksheet = writer.sheets['CompareResults']
            #self.auto_adjust_column_width(df_false, worksheet)
        
    def auto_adjust_column_width(self, df, worksheet, mode='all', target=[]):
        # 計算每欄最大字串長度（含欄名）
        max_lens = []
        for i, col in enumerate(df.columns, 1):
            # 欄名長度
            max_len = len(str(col))
            # 欄位資料長度最大值
            col_len = df[col].astype(str).map(len).max()
            max_len = max(max_len, col_len)
            max_lens.append(max_len)

        # 設定欄寬（加2作為緩衝）
        for i, width in enumerate(max_lens, 1):
            col_letter = get_column_letter(i)
            worksheet.column_dimensions[col_letter].width = width + 2
        
if __name__ == '__main__':
    main()

def main():
    script_dir = os.path.dirname(os.path.realpath(sys.argv[0]))
    golden_map = 'E-FAB071000-1031-T-3_RT_NEWCAL.xlsx'
    overlap = ['E-FAB071000-1101-T-3_HT_NEWCAL.xlsx','E-FAB071000-122R-F-4_CP4_RT.xlsx','E-FAB071000-122H-F-4_CP4_HT.xlsx']
    corr_map = "correlation_map.csv"

    # 處理相對路徑
    if not os.path.isabs(golden_map):
        golden_map = os.path.join(script_dir, golden_map)

    overlap_paths = []
    for file in overlap:
        file = file.strip()
        if file and not os.path.isabs(file):
            overlap_paths.append(os.path.join(script_dir, file))
        elif file:
            overlap_paths.append(file)

    # Check if files exist to avoid crash if they don't (since they are hardcoded examples)
    if os.path.exists(golden_map):
        start = MapAnalysis(golden_path=golden_map,
                    overlap_path = overlap_paths
                    )
        start.map_load(golden_map)
        for i, file in enumerate(overlap_paths):
            if os.path.exists(file):
                start.map_load(file)
            else:
                logger.warning(f"File not found: {file}")
        start.correlation_map_build()
        start.correlation(corr_map)
    else:
        logger.warning(f"Golden map not found: {golden_map}. This is expected if running without example data.")