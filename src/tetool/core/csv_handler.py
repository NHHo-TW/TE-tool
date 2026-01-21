# -*- coding: utf-8 -*-
"""
Author

Version History:
1.2.0:
    - 修正 CSV 用的 spec 有 NONE 的情況會直接跳錯誤的問題
    
1.1.0:
    - 修正 re.findall(r'id_(\d+).csv', file) -> re.findall(r'id_(\d+(?:_\d+)?)\.csv', file)
      用來處理 ID 有掛底線的情況 (ex: 1011, 1011_1)
    
1.0.0:
    - 完成 csv 資料撈取，可針對部分/全部測試項座獨立 csv 切割 (target_list, default all)
    - 可根據 test id/test name 做選擇 (fit_rule)
    - 將篩選的測試項撈出後轉換成 xlsx 格式，並繪製 hst 資料圖
"""

import os
import sys
import csv
import pandas as pd
import re

from scipy import stats
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

from openpyxl import load_workbook
from openpyxl.drawing.image import Image
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import PatternFill

from collections import defaultdict
from tetool.config.logging import setup_logger

class DataAnalysis():
    def __init__(self, logger, fit_rule, path_in, path_out, source_file, target_list=[], multi_file_list=[], **kwargs):
        self.logger = logger
        self.fit_rule = fit_rule
        self.path_in  = path_in
        self.path_out = path_out
        self.source_file_name = source_file[:-4]
        self.source_file = self.path_in+'/'+source_file
        self.target_list = target_list
        self.multi_file_list = multi_file_list
        
        self.cleaner = DataCleaner(self.logger)
        
        self.compare_en = kwargs.get('compare_en', False)

        self.unit_multiplier = {
            'G': 1e9, 'M': 1e6, 'K': 1e3, 'm': 1e-3, 'u': 1e-6, 'n': 1e-9, 'p': 1e-12
        }
        self.unit_list = {
            'V': 'Voltage', 'A': 'Amphere', 'Hz': 'Hertz', 'R': 'ohms', 'W': 'Walt', 'S': 'Time',
            'Const': 'Const'
        }
        
    def csv_read(self):
        self.total_dict = defaultdict(list)
        self.test_dict  = defaultdict(list)
        self.total_list = []
        self.spec_high  = []
        self.spec_low   = []
        
        with open(self.source_file, "r", newline="") as csvfile:
            reader = csv.reader(csvfile)
            row = next(reader)
            if self.fit_rule == 'id':
                self.total_list = row[8:]
                row = next(reader)
            elif self.fit_rule == 'name':
                row = next(reader)
                self.total_list = row[8:]
            else:
                self.logger.info(f"Fit Rule is wrong: {fit_rule}")
            if self.target_list == []: self.target_list = self.total_list
            self.total_dict = {element: index + 8 for index, element in enumerate(self.total_list)}
            next(reader) # DPIN
            self.spec_high = next(reader)
            self.spec_low  = next(reader)
            self.item_unit = next(reader)
            next(reader) # Title
            for row in reader:
                now_coor = 'X' + row[5] + 'Y' + row[6]
                '''
                numeric_data = row[:8]
                for x in row[8:]:
                    try:
                        if x.isdigit():
                            numeric_data.append(int(x))
                        else:
                            numeric_data.append(float(x))
                    except ValueError:
                        self.logger.debug(f"Convert Value Error: {x}")
                        numeric_data.append(x)
                    except Exception as e:
                        self.logger.error(f"Convert Error: {e}")
                self.test_dict[now_coor] = numeric_data
                '''
                if row[5] != '' and row[6] != '':
                    self.test_dict[now_coor] = row
                
    def target_split(self):
        for x in self.target_list:
            try:
                key_index = self.total_dict[x]
            except KeyError:
                self.logger.warning(f'There is no {x} in your log')
                continue
                
            new_csv = self.path_out + '/' + self.source_file_name + '_' + self.fit_rule + '_' + str(x) + '.csv'
            with open(new_csv, "w", newline="") as csvfile:
                field = ['SEQ','TestTime','Wafer','Sample','DUT','X','Y','BIN']
                fieldnames = field + [x]
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                r = {}
                for key in self.test_dict.keys():
                    value = self.test_dict[key][:8] + [self.test_dict[key][key_index]]
                    r.update(dict(zip(fieldnames,value)))
                    writer.writerow(r)
    
    def data_process_folder(self, del_en=True, auto_clean=True):
        all_file_name = os.listdir(self.path_out)
        csv_files = [file for file in all_file_name if os.path.splitext(file)[1] == '.csv']
        for file in csv_files:
            full_path = os.path.join(self.path_out, file)
            if self.fit_rule == 'id':
                file_key = re.findall(r'id_(\d+(?:_\d+)?)\.csv', file)
                #file_key = re.findall(r'id_(\d+).csv', file)
                #file_key = match[0]
            elif self.fit_rule == 'name':
                file_key = re.findall(r'name_(\w+).csv', file)
            try:
                df = pd.read_csv(
                    full_path,
                    #header=0,                # 指定哪一行是標題
                    #skip_blank_lines=True,   # 忽略空白行
                    #index_col=False,         # 不自動將第一列作為索引
                    #encoding='utf-8-sig'     # 處理編碼問題
                )
                #df = df.dropna(how='all').iloc[:-1]  # 刪除全 NaN 的行
            except pd.errors.EmptyDataError:
                self.logger.error(f"Warning: File {full_path} is empty.")
                return pd.DataFrame()
            except pd.errors.ParserError as e:
                self.logger.error(f"Failed to parse {full_path}: {e}")
            
            try:
                df['HLimit'] = self.spec_high[self.total_dict[file_key[0]]]
                df['LLimit'] = self.spec_low[self.total_dict[file_key[0]]]
                df['Unit']   = self.item_unit[self.total_dict[file_key[0]]]
            except IndexError:
                self.logger.error(f"Flist index out of range at {file}")
                continue
            
            df['TotalTestCount'] = ''
            df['PassCount'] = ''
            df['FailCount'] = ''
            df['ErrorCount'] = ''
            df['OverFlowCount'] = ''
            df['EffecDataCount'] = ''
            df['Mean'] = ''
            df['Variance'] = ''
            df['Sigma'] = ''
            df['1.96-Sigma'] = ''
            df['2-Sigma'] = ''
            df['3-Sigma'] = ''
            df['5-Sigma'] = ''
            df['7-Sigma'] = ''
            df['MaximumValue'] = ''
            df['MinimumValue'] = ''
            df['MaxScale'] = ''
            df['MinScale'] = ''
            df['Cp'] = ''
            df['Cpk'] = ''
            
            #df.iloc[:, 8:11] = df.iloc[:, 8:11].astype(float)
            #df.isetitem(slice(8, 11), df.iloc[:, 8:11].astype(float))
            #Ver 1.2.0
            for col_idx in range(8, 11):
                try:
                    # 嘗試用 astype 轉換單一欄位
                    #df.iloc[:, col_idx] = df.iloc[:, col_idx].astype(float)
                    df.isetitem(col_idx, df.iloc[:, col_idx].astype(float))
                except ValueError:
                    # 轉換失敗 改用 to_numeric
                    if col_idx == 8:
                        df.isetitem(col_idx, pd.to_numeric(df.iloc[:, col_idx], errors='coerce'))
                    elif col_idx == 9:
                        df.isetitem(col_idx, pd.to_numeric(df.iloc[:, col_idx], errors='coerce').fillna(9999))
                    elif col_idx == 10:
                        df.isetitem(col_idx, pd.to_numeric(df.iloc[:, col_idx], errors='coerce').fillna(-9999))
            
            cal_data = self.data_cal(df)
            
            stats = {
                'Mean':           cal_data[0],
                'Sigma':          cal_data[1],
                '1.96-Sigma':     cal_data[1] * 1.96,
                '2-Sigma':        cal_data[1] * 2,
                '3-Sigma':        cal_data[1] * 3,
                '5-Sigma':        cal_data[1] * 5,
                '7-Sigma':        cal_data[1] * 7,
                'Variance':       cal_data[2],
                'TotalTestCount': cal_data[3],
                'PassCount':      cal_data[4],
                'FailCount':      cal_data[3] - cal_data[4],
                }
            df.loc[0, stats.keys()] = stats.values()
            
            if auto_clean:
                clean_data = df.copy()
                clean_data = clean_data[(clean_data[clean_data.columns[8]].notnull()) & (clean_data[clean_data.columns[8]] != "")]
                clean_data[clean_data.columns[8]] = self.cleaner.auto_remove_outliers(clean_data.iloc[:, 8], verbose=False)
                #self.cleaner.plot_distribution()
                #df_stats = self.cleaner.get_stats()
                cal_data = self.data_cal(clean_data)
                stats = {
                    'Mean':           cal_data[0],
                    'Sigma':          cal_data[1],
                    '1.96-Sigma':     cal_data[1] * 1.96,
                    '2-Sigma':        cal_data[1] * 2,
                    '3-Sigma':        cal_data[1] * 3,
                    '5-Sigma':        cal_data[1] * 5,
                    '7-Sigma':        cal_data[1] * 7,
                    'Variance':       cal_data[2],
                    'TotalTestCount': cal_data[3],
                    'PassCount':      cal_data[4],
                    'FailCount':      cal_data[3] - cal_data[4],
                    }
                df.loc[1, stats.keys()] = stats.values()
                
            
            if self.compare_en:
                df = self.compare_data(df)
            
            excel_path = full_path.replace('csv', 'xlsx')
            df.to_excel(excel_path, sheet_name='數據', index=False)
            
            try:
                # 載入 Excel 檔案
                wb = load_workbook(excel_path)
                sheet = wb['數據']
                # 定義紅色填充
                red_fill = PatternFill(start_color='FF0000', end_color='FF0000', fill_type='solid')
                # 建立條件格式規則 - 修改運算符為 'between' 或其他適合的運算符
                #rule = CellIsRule(
                #    operator='between',
                #    formula1='J2',  # 下限
                #    formula2='K2',  # 上限
                #    stopIfTrue=True, 
                #    fill=red_fill
                #)
    
                # 使用 FormulaRule 來處理更複雜的公式
                rule = FormulaRule(
                formula=['OR(I2>J2, I2<K2)'], 
                    stopIfTrue=True, 
                    fill=red_fill
                )
                # 套用條件格式規則到整個 data 列
                #sheet.conditional_formatting.add(f'{self.column_index_to_letter(8)}2:{self.column_index_to_letter(8)}{sheet.max_row}', rule)  # 調整範圍以匹配你的資料
                sheet.conditional_formatting.add(f'I2:I{sheet.max_row}', rule)
                wb.save(excel_path)
            except Exception as e:
                print (f"There is something wrong at format step: {e}")

            self.hst_plot_auto(df, file_key[0], excel_path)
            
        if del_en ==  True:
            for file in csv_files:
                full_path = os.path.join(self.path_out, file)
                os.remove(full_path)

    def compare_data(self, df):
        df = df.copy()
        com_name = df.columns[8]
        for file in self.multi_file_list:
            filename = os.path.basename(file)
            name_only = os.path.splitext(filename)[0]
            
            # 先讀入檔案來提取欄位名稱
            df_tmp = pd.read_csv(file, header=None)
            
            # 取得前半欄位名稱
            prefix_cols = df_tmp.iloc[6, 0:8].tolist()
            
            # 取得後半欄位名稱
            suffix_cols = df_tmp.iloc[0, 8:].tolist()
            
            # 合併成新的欄位名稱
            new_columns = prefix_cols + suffix_cols
            
            # 正式讀取並跳過前 7 行
            df_tmp = pd.read_csv(file, skiprows=7, header=None)
            
            # 設定新的欄位名稱
            df_tmp.columns = new_columns
            
            #selected_df = pd.read_csv(file, usecols=['DUT', 'X', 'Y', 'BIN', com_name])
            selected_df = df_tmp[['DUT', 'X', 'Y', 'BIN', com_name]]
            selected_df_renamed = selected_df.rename(columns={
                'DUT': name_only + '_DUT',
                'BIN': name_only + '_BIN', 
                com_name: name_only + '_' + com_name
            })
            merged_df = df.merge(selected_df_renamed, on=['X', 'Y'], how='left')
            
        return merged_df

    def hst_plot(self, df1, corr_id, excel_path, std_times=5, plt_del=True, auto_clean=True):
        if auto_clean:
            ref_stastic = 1
        else :
            ref_stastic = 0
            
        mean_val = df1.loc[ref_stastic, 'Mean']
        std_val = df1.loc[ref_stastic, 'Sigma']
        l_spec = df1.loc[ref_stastic, 'LLimit']
        h_spec = df1.loc[ref_stastic, 'HLimit']
        l_edge = l_spec - abs(l_spec) * 0.2
        h_edge = h_spec + abs(h_spec) * 0.2
        x_unit = df1.loc[ref_stastic, 'Unit']
        
        if x_unit == '': x_unit = 'Const'
        
        num = 50  # 生成 n 個區間
        # 生成區間邊界
        bins = np.linspace(l_edge, h_edge, num+1)
        # 計算區間寬度
        #width = np.diff(bins)[0]  # 取第一個區間寬度
        # 生成動態標籤
        #labels = [f"{bins[i]}-{bins[i] + width}" for i in range(len(bins)-1)]
        labels = bins[:-1]
        
        try:
            group_df = pd.DataFrame({
                corr_id: pd.cut(df1[corr_id], bins = bins, labels=labels, include_lowest=True),
                })
        except:
            self.logger.warning(f'The spec can split, item: {corr_id}')
            return
        else:
            hst_df = group_df.groupby(corr_id).size().reset_index(name='Count')
        #hst_df["corr_id_str"] = hst_df[corr_id].astype(str)
        #print(hst_df["corr_id_str"].unique())
        
        plt.figure(figsize=(16, 9))
        plt.hist(df1[corr_id], bins=bins, color='b', alpha=0.7, edgecolor='black')  # 直接用原始數據
        plt.xlabel(x_unit)
        plt.ylabel("Count")
        plt.title(corr_id)
        plt.xticks(bins, rotation=90)  # 旋轉 X 軸標籤，避免擁擠
        plt.grid(axis="both", linestyle="--", alpha=0.7)  # 增加網格線，提高可讀性
        plt.axvline(mean_val, color='r', linestyle='--', label='Mean:' + str(round(mean_val,3))) #round顯示小數點後幾位數
        plt.axvline(h_spec, color='g', linestyle='--', label='H Limit: ' + str(round(h_spec,3)))
        plt.axvline(l_spec, color='g', linestyle='--', label='L Limit: ' + str(round(l_spec, 3)))
        plt.axvline(mean_val+std_val*std_times, color='y', linestyle='--', label=str(std_times) + '-Sigma: ' + str(round(mean_val+std_val*std_times,3)))
        plt.axvline(mean_val-std_val*std_times, color='y', linestyle='--', label=str(std_times) + '-Sigma: ' + str(round(mean_val-std_val*std_times, 3)))
        
        plt.legend()
        #plt.show()
        plt.savefig('temp.png')
        plt.close('all')
        
        try:
            with pd.ExcelWriter(excel_path, engine="openpyxl", mode="a") as writer:
                hst_df.to_excel(writer, sheet_name='HST整理', index=False)
            # 使用 openpyxl 載入檔案並插入圖片
            wb = load_workbook(excel_path)
            sheet = wb['HST整理']
            img = Image('temp.png')
            sheet.add_image(img, 'K1')  # 替換為實際座標
            wb.save(excel_path)
            
        except Exception as e:
            self.logger.error(f"Failed to excel {excel_path}: {e}")
        if plt_del == True: os.remove('temp.png')
            
    def hst_plot_auto(self, df1, corr_id, excel_path, std_times=5, plt_del=True, auto_clean=True):
        # Setup figure and common parameters
        plt.style.use('ggplot') # 設定整體的圖形風格
        plt.rcParams.update({'font.size': 10})
        
        clean_data = df1.copy()
        clean_data = clean_data[(clean_data[clean_data.columns[8]].notnull()) & (clean_data[clean_data.columns[8]] != "")]

        if auto_clean:
            #clean_data[clean_data.columns[8]] = self.cleaner.auto_remove_outliers(clean_data.iloc[:, 8])
            clean_data[clean_data.columns[8]] = self.cleaner.remove_outliers(clean_data.iloc[:, 8], 'iqr', factor=100)
            #self.cleaner.plot_distribution()
            #df_stats = self.cleaner.get_stats()
            clean_data = clean_data.dropna(subset=[clean_data.columns[8]])
            removed_df = df1.loc[~df1.index.isin(clean_data.index)].reset_index(drop=True)
            ref_stastic = 1
        else :
            ref_stastic = 0
            
        mean_val = df1.loc[ref_stastic, 'Mean']
        std_val = df1.loc[ref_stastic, 'Sigma']
        l_spec = df1.loc[ref_stastic, 'LLimit']
        h_spec = df1.loc[ref_stastic, 'HLimit']
        x_unit = df1.loc[ref_stastic, 'Unit']
        
        if x_unit == '': x_unit = 'Const'
        
        # =============== 1. Two-panel plot (Zoomed-out and Zoomed-in) ==================
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
        fig.suptitle("Two-Panel View: Full Range and Zoomed", fontsize=14)
        # Define ranges
        full_min = min(l_spec - abs(l_spec) * 0.2, df1[corr_id].min())
        full_max = max(h_spec + abs(h_spec) * 0.2, df1[corr_id].max())
        zoom_margin = (clean_data[corr_id].max() - clean_data[corr_id].min()) * 0.2
        zoom_min = clean_data[corr_id].min() - zoom_margin
        zoom_max = clean_data[corr_id].max() + zoom_margin
        # Top panel: Full range
        counts1, bins1, patches1 = ax1.hist(df1[corr_id], bins=50, color='b', alpha=0.7, edgecolor='black')
        ax1.set_xlim(full_min, full_max)
        ax1.set_title("Full Spec Range View")
        ax1.axvline(mean_val, color='r', linestyle='--', label=f'Mean: {mean_val:.3f}')
        ax1.axvline(h_spec, color='g', linestyle='--', label=f'H Limit: {h_spec:.3f}')
        ax1.axvline(l_spec, color='g', linestyle='--', label=f'L Limit: {l_spec:.3f}')
        ax1.set_ylabel("Count")
        ax1.grid(True, linestyle="--", alpha=0.7)
        ax1.legend()
        
        # Bottom panel: Zoomed in on data
        counts2, bins2, patches2 = ax2.hist(clean_data[corr_id], bins=50, color='b', alpha=0.7, edgecolor='black')
        ax2.set_xlim(zoom_min, zoom_max)
        ax2.set_title("Zoomed View of Data Distribution")
        ax2.axvline(mean_val, color='r', linestyle='--', label=f'Mean: {mean_val:.3f}')
        ax2.axvline(mean_val+std_val*std_times, color='y', linestyle='--', label=f'{std_times}-Sigma: {(mean_val+std_val*std_times):.3f}')
        ax2.axvline(mean_val-std_val*std_times, color='y', linestyle='--', label=f'{std_times}-Sigma: {(mean_val-std_val*std_times):.3f}')
        ax2.set_xlabel(self.unit_list[x_unit])
        ax2.set_ylabel("Count")
        ax2.grid(True, linestyle="--", alpha=0.7)
        ax2.legend()

        plt.tight_layout() # 子圖布局優化
        plt.subplots_adjust(hspace=0.3)
        plt.savefig('two_panel_plot.png')
        #plt.show()
        plt.close()
        
        # =============== 2. Histogram with Box Plot ==================
        fig, (ax_hist, ax_box) = plt.subplots(2, 1, figsize=(12, 8), height_ratios=[3, 1], sharex=True)
        fig.suptitle("Histogram with Box Plot", fontsize=14)

        # Histogram on top subplot
        counts, bins, patches = ax_hist.hist(clean_data[corr_id], bins=50, color='b', alpha=0.7, edgecolor='black')

        # Add reference lines to histogram
        ax_hist.axvline(mean_val, color='r', linestyle='--', label=f'Mean: {mean_val:.3f}')
        ax_hist.axvline(h_spec, color='g', linestyle='--', label=f'H Limit: {h_spec:.3f}')
        ax_hist.axvline(l_spec, color='g', linestyle='--', label=f'L Limit: {l_spec:.3f}')
        ax_hist.axvline(mean_val+std_val*std_times, color='y', linestyle='--', label=f'{std_times}-Sigma: {(mean_val+std_val*std_times):.3f}')
        ax_hist.axvline(mean_val-std_val*std_times, color='y', linestyle='--', label=f'{std_times}-Sigma: {(mean_val-std_val*std_times):.3f}')

        ax_hist.set_ylabel("Count")
        ax_hist.grid(True, linestyle="--", alpha=0.7)
        ax_hist.legend()

        # Box plot on bottom subplot
        #ax_box.boxplot(clean_data[corr_id][clean_data[corr_id].notnull()], vert=False, widths=0.7)
        ax_box.boxplot(clean_data[corr_id], vert=False, widths=0.7)
        ax_box.set_xlabel(self.unit_list[x_unit])
        ax_box.grid(True, linestyle="--", alpha=0.7)

        plt.tight_layout()
        plt.subplots_adjust(hspace=0.1)  # Reduce space between subplots
        plt.savefig('histogram_with_boxplot.png')
        #plt.show()
        plt.close()
        
        # =============== 3. Log Scale Histogram ==================
        plt.figure(figsize=(12, 8))
        plt.title("Log Scale Histogram", fontsize=14)

        counts, bins, patches = plt.hist(df1[corr_id], bins=50, color='b', alpha=0.7, edgecolor='black')

        # Add reference lines
        plt.axvline(mean_val, color='r', linestyle='--', label=f'Mean: {mean_val:.3f}')
        plt.axvline(h_spec, color='g', linestyle='--', label=f'H Limit: {h_spec:.3f}')
        plt.axvline(l_spec, color='g', linestyle='--', label=f'L Limit: {l_spec:.3f}')
        plt.axvline(mean_val+std_val*std_times, color='y', linestyle='--', label=f'{std_times}-Sigma: {(mean_val+std_val*std_times):.3f}')
        plt.axvline(mean_val-std_val*std_times, color='y', linestyle='--', label=f'{std_times}-Sigma: {(mean_val-std_val*std_times):.3f}')

        plt.yscale('log')  # This is the key for log scale
        plt.xlabel(self.unit_list[x_unit])
        plt.ylabel("Count (log scale)")
        plt.grid(True, which="both", linestyle="--", alpha=0.7)
        plt.legend()
        plt.tight_layout()
        plt.savefig('log_scale_histogram.png')
        plt.close()
        
        # =============== 4. Histogram with CDF ==================
        fig, ax1 = plt.subplots(figsize=(12, 8))
        fig.suptitle("Histogram with Cumulative Distribution Function", fontsize=14)

        # Histogram
        counts, bins, patches = ax1.hist(df1[corr_id], bins=50, color='b', alpha=0.5, 
                                      edgecolor='black', label="Frequency")
        ax1.set_xlabel(self.unit_list[x_unit])
        ax1.set_ylabel("Count", color='b')
        ax1.tick_params(axis='y', labelcolor='b')
        ax1.grid(True, linestyle="--", alpha=0.7)

        # Reference lines
        ax1.axvline(mean_val, color='r', linestyle='--', label=f'Mean: {mean_val:.3f}')
        ax1.axvline(h_spec, color='g', linestyle='--', label=f'H Limit: {h_spec:.3f}')
        ax1.axvline(l_spec, color='g', linestyle='--', label=f'L Limit: {l_spec:.3f}')

        # Create second y-axis for CDF
        ax2 = ax1.twinx()
        # Calculate CDF
        sorted_data = np.sort(df1[corr_id])
        cdf = np.arange(1, len(sorted_data) + 1) / len(sorted_data)
        # Plot CDF
        ax2.plot(sorted_data, cdf, 'r-', linewidth=2, label='CDF')
        ax2.set_ylabel('Cumulative Probability', color='r')
        ax2.tick_params(axis='y', labelcolor='r')
        ax2.set_ylim(0, 1.05)

        # Combine legends
        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left')

        plt.tight_layout()
        plt.savefig('histogram_with_cdf.png')
        plt.close()
        
        try:
            # 使用 openpyxl 載入檔案並插入圖片
            wb = load_workbook(excel_path)
            if "HST_All" not in wb.sheetnames:
                wb.create_sheet("HST_All")
            sheet = wb['HST_All']
            img = Image('two_panel_plot.png')
            sheet.add_image(img, 'A1')  # 替換為實際座標
            img = Image('histogram_with_boxplot.png')
            sheet.add_image(img, 'A31')  # 替換為實際座標
            img = Image('log_scale_histogram.png')
            sheet.add_image(img, 'P1')  # 替換為實際座標
            img = Image('histogram_with_cdf.png')
            sheet.add_image(img, 'P31')  # 替換為實際座標
            
            # 定義要寫入的欄位名稱和 Excel 欄位位置
            columns_mapping = {
                'SEQ': 1,
                corr_id: 8,
            }
            # 指定起始位置 A61 對應的列與欄
            start_row = 61
            sheet.cell(row=60, column=1, value='remove_data')
            j = 0
            for col_name, excel_col in columns_mapping.items():
                j = j + 1
                for i in range(removed_df.shape[0]):
                    sheet.cell(row=start_row + i, column=j, value=removed_df.at[i, col_name])
            wb.save(excel_path)
            
        except Exception as e:
            self.logger.error(f"Failed to excel {excel_path}: {e}")
        
        if plt_del == True:
            os.remove('two_panel_plot.png')
            os.remove('histogram_with_boxplot.png')
            os.remove('log_scale_histogram.png')
            os.remove('histogram_with_cdf.png')
        
    def data_cal(self, df):
        avg = df.iloc[:, 8].mean()
        std = df.iloc[:, 8].std()
        variance = df.iloc[:, 8].var()
        total_count = df.iloc[:, 8].notna().sum()
        pass_count = ((df.iloc[:, 8] >= df.loc[:, 'LLimit']) & (df.iloc[:, 8] <= df.loc[:, 'HLimit'])).sum()
        return avg, std, variance, total_count, pass_count

    def column_index_to_letter(self, column_index):
        """將數字索引轉換為 Excel 列字母索引"""
        result = ""
        while column_index > 0:
            column_index, remainder = divmod(column_index - 1, 26)
            result = chr(65 + remainder) + result
        return result

class DataCleaner:
    """
    數據清理與離群值檢測類別，提供多種離群值檢測方法並能自動選擇最適合的方法
    """
    
    def __init__(self, logger):
        """初始化 DataCleaner 類別"""
        self.last_removed_count = 0
        self.last_method_used = None
        self.clean_data = None
        self.original_data = None

        self.logger = logger
    
    def remove_outliers_zscore(self, data, threshold=3):
        """使用 Z-score 方法檢測並移除離群值"""
        z_scores = np.abs((data - data.mean()) / data.std())
        clean_data = data[z_scores < threshold]
        #remove_data = data[z_scores > threshold]
        return clean_data
    
    def remove_outliers_iqr(self, data, factor=1.5):
        """使用 IQR 方法檢測並移除離群值"""
        Q1 = data.quantile(0.25)
        Q3 = data.quantile(0.75)
        IQR = Q3 - Q1
        clean_data = data[(data >= Q1 - factor * IQR) & (data <= Q3 + factor * IQR)]
        #remove_data = data[(data < Q1 - factor * IQR) | (data > Q3 + factor * IQR)]
        return clean_data
    
    def remove_outliers_mad(self, data, threshold):
        median = data.median()
        mad = (data - median).abs().median()
        # 計算MAD分數
        mad_scores = 0.6745 * (data - median).abs() / mad if mad > 0 else np.zeros_like(data)
        # 標記非極端值
        mask = mad_scores < threshold
        # 保存移除的極端值數量
        self.last_removed_count = len(data) - np.sum(mask)
        #remove_data = data[~mask]
        return data[mask]
    
    def auto_remove_outliers(self, data, z_threshold=3, iqr_factor=1.5, mad_threshold=3.5, verbose=True):
        """
        根據數據分布特性自動選擇最合適的離群值檢測方法
        
        參數:
            data: pandas Series 或類似數組
            z_threshold: Z-score方法的閾值
            iqr_factor: IQR方法的倍數因子
            verbose: 是否輸出處理信息
            
        返回:
            清理後的數據
        """
        self.original_data = data.copy()
        
        # 檢查數據是否足夠進行分析
        if len(data) < 20:
            if verbose:
                print("數據量太少，不進行離群值處理")
            self.last_method_used = "none"
            self.clean_data = data.copy()
            return data.copy()
        
        # 1. 檢查數據正態性 - 使用Shapiro-Wilk檢驗
        try:
            sample_data = data.sample(min(5000, len(data))) if len(data) > 5000 else data
            stat, p_value = stats.shapiro(sample_data)
            is_normal = p_value > 0.05  # p值大於0.05認為是正態分布
        except:
            # 如果檢驗失敗，默認為非正態
            is_normal = False
            p_value = 0
        
        # 2. 檢查數據偏斜程度
        skewness = stats.skew(data)
        high_skew = abs(skewness) > 1.0
        
        # 3. 檢查數據峰度
        kurtosis = stats.kurtosis(data)
        heavy_tail = kurtosis > 1.0
        
        # 定義中等偏斜和中等尾部的條件
        moderate_skew = (0.5 < abs(skewness) < 1.0)
        moderate_tail = (0.5 < abs(kurtosis) < 2.0)
        
        # 4. 根據數據特性選擇方法
        if is_normal and not high_skew and not heavy_tail:
            # 數據接近正態分布，使用Z-score方法
            if verbose:
                print("數據近似正態分布，使用Z-score方法")
            clean_data = self.remove_outliers_zscore(data, threshold=z_threshold)
            self.last_method_used = "zscore"
            
        elif moderate_skew or moderate_tail:  # 增加一個中等偏斜或尾部稍重的條件
            # 使用MAD方法處理中等偏斜的數據
            if verbose:
                print(f"數據有中等偏斜 (偏斜: {skewness:.2f}, 峰度: {kurtosis:.2f})，使用MAD方法")
            clean_data = self.remove_outliers_mad(data, threshold=mad_threshold)
            self.last_method_used = "mad"
        else:
            # 數據非正態或有明顯偏斜/尾部過重，使用IQR方法
            if verbose:
                print(f"數據不符合正態分布 (p值: {p_value:.6f}, 偏斜: {skewness:.2f}, 峰度: {kurtosis:.2f})，使用IQR方法")
            clean_data = self.remove_outliers_iqr(data, factor=iqr_factor)
            self.last_method_used = "iqr"
        
        # 5. 顯示清理效果
        self.last_removed_count = len(data) - len(clean_data)
        if verbose:
            print(f"已移除 {self.last_removed_count} 個離群值 ({self.last_removed_count/len(data)*100:.2f}%)")
        
        self.clean_data = clean_data
        return clean_data
    
    def remove_outliers(self, data, method='auto', **kwargs):
        """
        根據指定方法或自動選擇最合適的方法移除極端值
    
        Parameters:
            -----------
            data : array-like
            要處理的數據
            method : str, default='auto'
            'auto', 'zscore', 'iqr', 'mad' 其中之一
            **kwargs : 
                傳遞給各個方法的參數
        
        Returns:
            --------
            array-like
            移除極端值後的數據
        """
        if method == 'auto':
            # 現有的自動選擇邏輯
            return self._auto_remove_outliers(data, **kwargs)
        elif method == 'zscore':
            threshold = kwargs.get('threshold', 3.0)
            return self.remove_outliers_zscore(data, threshold=threshold)
        elif method == 'iqr':
            factor = kwargs.get('factor', 1.5)
            return self.remove_outliers_iqr(data, factor=factor)
        elif method == 'mad':
            threshold = kwargs.get('threshold', 3.5)
            return self.remove_outliers_mad(data, threshold=threshold)
        else:
            raise ValueError("方法必須是 'auto', 'zscore', 'iqr' 或 'mad'")
        
    def plot_distribution(self, show_outliers=True, bins=30, figsize=(12, 8)):
        """
        繪製數據分布圖，顯示原始數據與清理後的數據分布
        
        參數:
            show_outliers: 是否單獨標記離群值
            bins: 直方圖的bins數量
            figsize: 圖形大小
        """
        if self.original_data is None or self.clean_data is None:
            print("請先執行 auto_remove_outliers 方法")
            return
            
        plt.figure(figsize=figsize)
        
        # 創建子圖
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=figsize)
        
        # 繪製原始數據分布
        sns.histplot(self.original_data, bins=bins, kde=True, ax=ax1)
        ax1.set_title("原始數據分布")
        
        # 繪製清理後數據分布
        sns.histplot(self.clean_data, bins=bins, kde=True, ax=ax2)
        ax2.set_title(f"清理後數據分布 (移除 {self.last_removed_count} 個離群值)")
        #ax2.set_xlim(ax1.get_xlim())
        
        # 繪製箱型圖比較
        if show_outliers and self.last_removed_count > 0:
            # 標記離群值 (原始數據中的點但不在清理後數據中)
            outliers = self.original_data[~self.original_data.isin(self.clean_data)]
            
            # 箱型圖比較
            sns.boxplot(data=[self.original_data, self.clean_data], ax=ax3)
            ax3.set_xticklabels(['原始數據', '清理後數據'])
            ax3.set_title("箱型圖比較")
        
        plt.tight_layout()
        plt.show()
        
    def get_stats(self):
        """獲取原始數據與清理後數據的統計信息"""
        if self.original_data is None or self.clean_data is None:
            print("請先執行 auto_remove_outliers 方法")
            return None
            
        stats_df = pd.DataFrame({
            '原始數據': [
                len(self.original_data),
                self.original_data.mean(),
                self.original_data.std(),
                self.original_data.min(),
                self.original_data.quantile(0.25),
                self.original_data.median(),
                self.original_data.quantile(0.75),
                self.original_data.max(),
                stats.skew(self.original_data),
                stats.kurtosis(self.original_data)
            ],
            '清理後數據': [
                len(self.clean_data),
                self.clean_data.mean(),
                self.clean_data.std(),
                self.clean_data.min(),
                self.clean_data.quantile(0.25),
                self.clean_data.median(),
                self.clean_data.quantile(0.75),
                self.clean_data.max(),
                stats.skew(self.clean_data),
                stats.kurtosis(self.clean_data)
            ]
        }, index=['樣本數', '平均值', '標準差', '最小值', 'Q1', '中位數', 'Q3', '最大值', '偏斜度', '峰度'])
        
        return stats_df

#################### Main Program ####################
if __name__ == '__main__':
    main()

def main():
    logger = setup_logger(name = "DataAnalysis", log_file = "app.log", level = "DEBUG")
    fit_rule = 'id' # id/name
    del_en = True
    
    # Use CWD
    dir_path = os.getcwd() # os.path.dirname(os.path.realpath(sys.argv[0]))
    in_dir_path = os.path.join(dir_path, "CSV")
    
    if not os.path.exists(in_dir_path):
        logger.warning(f"Input directory not found: {in_dir_path}")
        return

    all_file_name = os.listdir(in_dir_path)
    # Examples
    # target_list = ['2413', '2414']
    target_list = ['7025']
    #target_list = [str(i) for i in range(4001, 4999)]
    
    multi_file_list = []
    # compare_en = True # commented out as in original it was not used/commented in part?
    # actually original had compare_en = True at line 831. 
    # But kwargs .get('compare_en', False) is default.
    # We can keep it or make it configurable. For now, keep as example.
    
    for file in all_file_name:
        if not file.endswith('.csv'): continue
        
        file_name = file[:-4]
        source_name = file_name + '.csv'

        out_dir_path = os.path.join(dir_path, file_name)
        if not os.path.isdir(out_dir_path):
            os.mkdir(out_dir_path)
            
        data_in = DataAnalysis(logger, fit_rule, in_dir_path, out_dir_path, source_name, target_list)
        data_in.csv_read()
        data_in.target_split()
        data_in.data_process_folder(del_en)
