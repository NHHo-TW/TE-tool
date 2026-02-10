# -*- coding: utf-8 -*-
"""
V03 - 資料改用 TEST ID 作為對應輸出參考 (V02 採用 TEST NAME)
    - 新增 cover_enable 功能，
V04 - 新增 IM/VM 資料輸出
V05 - 修復 value 取值問題
    - 將單位轉換的函式改用字典完成
V06 - ND4Cap new method - shmoo_log_format
    - rename main program, as a library
    - import logger debug
"""
from collections import defaultdict
import csv
import sys
import os
import re
from time import time
from decimal import Decimal

from tetool.config.logging import setup_logger

class ND4Cap():
    def __init__(self, logger, cover_enable,path_in,path_out,log_file,csv_file):
        self.logger = logger
        self.cover_enable = cover_enable
        self.path_in  = path_in
        self.path_out = path_out
        self.log_file = self.path_in+'/'+log_file
        self.csv_file = self.path_out+'/'+csv_file
        self.TEST = 0 # for debug
        # 定義單位倍率字典
        self.unit_multiplier = {
            'G': 1e9, 'M': 1e6, 'K': 1e3, 'm': 1e-3, 'u': 1e-6, 'n': 1e-9, 'p': 1e-12
        }
        self.unit_list = {
            'V', 'A', 'Hz', 'R', 'W', 'S'
        }
    ###################### unit transfer ######################
    def unitTransfer(self, val_str, prefix = ""):
        try:
            # 處裡 ERROR 狀況
            if '***' in val_str:
                return None, prefix
            # 判斷是否為整數
            if val_str.lstrip('.').isdigit():
                val = int(val_str)
                return val, prefix
            # 處理浮點數和單位
            val = None
            unit_str = ""
            for i in range(len(val_str)-1,-1,-1):
                try:
                    val = float(val_str[:i+1])
                    unit_str = val_str[i+1:].strip()
                    break
                except ValueError:
                    continue
            # 使用單位倍率字典進行轉換
            if unit_str and unit_str[0] in self.unit_multiplier:
                val *= self.unit_multiplier[unit_str[0]]
                unit_str = unit_str[1:]
            # 自定義單位
            if prefix in self.unit_multiplier:
                val /= self.unit_multiplier[unit_str[0]]
                unit_str = prefix + unit_str
            return val, unit_str
        except Exception as e:
            print(f"Error processing val_str = {val_str}: {e}")
            return None, unit_str
    
    ###################### collect data ######################
    def collectData(self):
        multi_site         = defaultdict(list) # { DUT : [all_info] }
        self.die           = defaultdict(list) # { sample : [all_info] }
        self.die_xy        = defaultdict(list) # { coordinate : [all_info] }
        self.res           = defaultdict(list) # { "sample_item" : "result" }
        all_info           = []                # 0:datetime / 1:wafer / 2:sample / 3:Dut / 4:X / 5:Y / 6:BIN
        self.test_item_dic = defaultdict(list) # { Test Name: Test ID}
        self.dpin          = defaultdict(list) # { "sample_item" : "DPIN" }
        self.hlimit        = defaultdict(list) # { "sample_item" : "H Limit" }
        self.llimit        = defaultdict(list) # { "sample_item" : "L Limit" }
        self.unit          = defaultdict(list) # { "sample_item" : "Unite" }
        dut_assign         = 1                 # result dut
        pre_dut_assign     = 1
        dut_context_flag   = 0
        cat_context_flag   = False
        test_item_flag     = False
        test_item_idx      = 0                 # FT has space line between result
        pj_context_flag    = False             # pjudge
        vj_context_flag    = False             # vjudge
        maes_context_flag  = False             # IM/VM
    
        with open(self.log_file, 'r', encoding='utf-8') as f: #大檔案儲存
            for line_idx, line in enumerate(f):
                line = line.strip() #replace space and \n at top&end
                if not line:
                    pre_dut_assign = 1
                    test_item_idx = 0
                    continue

                # datetime
                if 'ADVANTEST DataLog' in line or 'Viewpoint DataLog' in line:
                    all_info = [line.split(':')[-1].replace('*','').strip()]
                    multi_site = {}
                    pj_context_flag = False
                    vj_context_flag = False
                    maes_context_flag  = False
                    test_item_flag = False
                    test_item_idx = 0
                    continue
                    
                # wafer / sample
                if 'Wafer Name' in line:
                    try:
                        # Robustly extract name and sample number
                        # Format: Wafer Name = <Name> ( <Sample> )
                        name_match = re.search(r'Wafer Name\s*=\s*(.*?)\s*\(', line)
                        sample_match = re.search(r'\(\s*(\d+)\s*\)', line)
                        
                        if name_match and sample_match:
                            wafer_name = name_match.group(1).strip()
                            sample_num = int(sample_match.group(1))
                            all_info += [wafer_name, sample_num]
                        else:
                            # Fallback if regex fails but standard split works (for simple cases)
                            temp = [x for x in line.split(' ') if x != '']
                            if len(temp) >= 4:
                                all_info += [temp[3], int(temp[-1].replace('(','').replace(')',''))]
                            else:
                                self.logger.warning(f"Line {line_idx}: Unexpected Wafer Name format: {line}")

                    except Exception as e:
                        self.logger.warning(f"Line {line_idx}: Failed to parse Wafer Name: {line} - {e}")
                    continue
    
                # dut
                if ('DUT' in line) and ('X' in line) and ('Y' in line):
                    dut_context_flag = True
                    continue
                elif (dut_context_flag):
                    temp = [x for x in line.split(' ') if x != '']
                    if (temp): #DUT X Y
                        try:
                            if len(temp) >= 3 and temp[0].isdigit():
                                dut_assign = int(temp[0]) #get dut no
                                multi_site[dut_assign] = all_info + temp
                                
                                coor_x = temp[1]
                                coor_y = temp[2]
                                coor_xy = 'X'+str(coor_x)+'Y'+str(coor_y)
                                #self.die_xy[coor_xy] = all_info + temp
                                if self.die_xy[coor_xy] == []:
                                    self.die_xy[coor_xy] = all_info + temp
                                        
                                all_info[2] = all_info[2]-1 #next: sample-1
                            else:
                                dut_context_flag = False # Assume end of DUT block if format mismatches
                        except Exception as e:
                             self.logger.warning(f"Line {line_idx}: Failed to parse DUT info: {line} - {e}")
                    else: #space line
                        dut_context_flag = False
                    continue
                
                # bin
                if ('DUT :' in line) and (not cat_context_flag):
                    cat_context_flag = True
                    temp = [x for x in line.split(' ') if x != '']
                    try:
                        dut_assign = int(temp[-1]) #get dut no
                    except Exception:
                        pass # Ignore if fail, might be noise
                elif ('Category' in line) and cat_context_flag:
                    temp = [x for x in line.split(' ') if x != '']
                    try:
                        BIN = int(temp[-1])-1 #bin-1
                        if dut_assign in multi_site.keys(): #always max cat
                            sample_info = multi_site[dut_assign]
                            
                            coor_x = sample_info[4]
                            coor_y = sample_info[5]
                            coor_xy = 'X'+str(coor_x)+'Y'+str(coor_y)
                            if len(self.die[self.die_xy[coor_xy][2]]) != 0 and self.cover_enable == True:
                                self.die[self.die_xy[coor_xy][2]][6] = BIN
                            else:
                                self.die[sample_info[2]] = sample_info + [BIN]
                    except Exception as e:
                         self.logger.warning(f"Line {line_idx}: Failed to parse BIN: {line} - {e}")
                        
                    continue
                elif (line=='') and cat_context_flag:
                    cat_context_flag = False
                    continue
                
                # judge result
                if line.startswith('**********'): #加速判定
                    try:
                        test_item_idx = 0
                        # robust check for test id
                        match = re.search(r'\[\s*Test\s*(\d+)\s*\]', line)
                        if match:
                             test_id = int(match.group(1))
                        else:
                             # Try fallback or skip
                             continue 
                             
                        # robust check for item name
                        item_match = re.search(r'"(.*?)"', line)
                        item = item_match.group(1) if item_match else "Unknown"

                        temp_arr1 = [test_id,]
                        temp_arr2 = [item,]
                        if ('] IM' in line) or ('] VM'in line):
                            pass
                        else:
                            self.test_item_dic.update(dict(zip(temp_arr1,temp_arr2)))
                        
                        # Initialize context flags
                        pj_context_flag = False
                        vj_context_flag = False
                        maes_context_flag  = False
                        test_item_flag = False

                        if ('] FT FAIL' in line) or ('] FT PASS'in line): #pjudge
                            pj_context_flag = True
                            test_item_flag = True
                            # For single site
                            if dut_assign in multi_site:
                                sample_info = multi_site[dut_assign]
                                if self.cover_enable == False:
                                    label = str(sample_info[2])+'_'+str(test_id) #sample_item
                                elif self.cover_enable == True:
                                    label = ""
                                    coor_xy = 'X'+str(sample_info[4])+'Y'+str(sample_info[5])
                                    temp_arr = self.die_xy[coor_xy]
                                    label = str(temp_arr[2])+'_'+str(test_id)
                                if ('PASS' in line):   self.res[label] = 0 # pat pass
                                elif ('FAIL' in line): self.res[label] = 1 # pat fail
                                temp_arr1 = [test_id,]
                                temp_arr2 = [0,]
                                temp_arr3 = ['',]
                                self.dpin.update(dict(zip(temp_arr1,temp_arr3)))
                                self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                                self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                                temp_arr2 = ['',]
                                self.unit.update(dict(zip(temp_arr1,temp_arr2)))
                        elif ('] VM ' in line) or ('] IM 'in line): # VM/IM
                            maes_context_flag  = True
                            test_item_flag = True
                        else: #vjudge (assuming anything else with *** and Test ID is vjudge candidate?)
                            # Check if it looks like vjudge start
                            vj_context_flag = True
                            test_item_flag = True
                    except Exception as e:
                        self.logger.warning(f"Line {line_idx}: Error parsing Test Header: {line} - {e}")
                        continue

                elif (pj_context_flag) and (line.startswith('DUT')):
                    test_item_idx = 1 #pjudge start
                    temp = [x for x in line.split(' ') if x != '']
                    try:
                        dut_assign = int(temp[-1]) #get dut no
                    except: pass
                elif (vj_context_flag) and (line.startswith('TestID')):
                    test_item_idx = 1 #vjudge start
                elif (maes_context_flag) and (line.startswith('TestID')):
                    test_item_idx = 1 #IM/VM start
                elif (not test_item_flag) or (test_item_idx==0):
                    continue
                elif (line==''):
                    pre_dut_assign = 1
                    test_item_idx = 0
                    continue
                elif (pj_context_flag): #pjudge
                    if dut_assign in multi_site:
                        sample_info = multi_site[dut_assign]
                        if self.cover_enable == False:
                            label = str(sample_info[2])+'_'+str(test_id) #sample_item
                        elif self.cover_enable == True:
                            label = ""
                            coor_xy = 'X'+str(sample_info[4])+'Y'+str(sample_info[5])
                            temp_arr = self.die_xy[coor_xy]
                            label = str(temp_arr[2])+'_'+str(test_id)
                        temp = [x for x in line.split(' ') if x != '']
                        if temp and (temp[0] == 'PASS'):
                            self.res[label] = 0 #pat pass
                            test_item_idx += 1
                        elif temp:
                            self.res[label] = 1 #pat fail
                            test_item_idx += 1
                elif (vj_context_flag): #vjduge
                    try:
                        temp = [x for x in line.split(' ') if x != '']
                        # Robust check for VJudge result line: TestID <id> <Result> <Val> <Unit> ... DUT <dut>
                        if len(temp) < 4: continue 
                        if not temp[-1].isdigit(): continue # Likely noise if last item isn't DUT number
                        
                        dut_assign = int(temp[-1]) #get dut no
                        sample_info = multi_site[dut_assign]
                        
                        temp_arr1 = [test_id,]
                        temp_arr2 = ['',]
                        self.dpin.update(dict(zip(temp_arr1,temp_arr2)))
                        
                        if self.cover_enable == False:
                            label = str(sample_info[2])+'_'+str(test_id) #sample_item
                        elif self.cover_enable == True:
                            label = ""
                            coor_xy = 'X'+str(sample_info[4])+'Y'+str(sample_info[5])
                            temp_arr = self.die_xy[coor_xy]
                            label = str(temp_arr[2])+'_'+str(test_id)
                        
                        if ('FAIL' in temp[1]) or ('OVERFLOW' in temp[1]) or ('ERROR' in temp[1]):
                            #if 'OVERFLOW' or 'ERROR' in temp[1]: temp[2] = '9999'
                            self.res[label] = self.unitTransfer(temp[2])[0]
                            temp_arr1 = [test_id,]
                            temp_arr2 = [self.unitTransfer(temp[3])[0],]
                            self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                            temp_arr2 = [self.unitTransfer(temp[4])[0],]
                            self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                            temp_arr2 = [self.unitTransfer(temp[2])[1],]
                            self.unit.update(dict(zip(temp_arr1,temp_arr2)))
                        else: #PASS
                            self.res[label] = self.unitTransfer(temp[1])[0]
                            temp_arr1 = [test_id,]
                            if re.search(r'\d+', temp[2]):
                                temp_arr2 = [self.unitTransfer(temp[2])[0],]
                                self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                                temp_arr2 = [self.unitTransfer(temp[3])[0],]
                                self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                            else: # Spec: None
                                temp_arr2 = [temp[2],]
                                self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                                temp_arr2 = [temp[3],]
                                self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                            temp_arr2 = [self.unitTransfer(temp[1])[1],]
                            self.unit.update(dict(zip(temp_arr1,temp_arr2)))
                        test_item_idx += 1
                    except Exception as e:
                        # Log debug but don't crash
                        pass
                elif (maes_context_flag): #IM/VM
                    try:
                        temp = [x for x in line.split(' ') if x != '']
                        if len(temp) < 5: continue
                        if not temp[-1].isdigit(): continue

                        dut_assign = int(temp[-1]) #get dut no
                        sample_info = multi_site[dut_assign]
                        if dut_assign != pre_dut_assign:
                            test_item_idx = 1
                            pre_dut_assign = dut_assign
                        pin_name = str(temp[-2])
                        
                        test_id_ex = str(test_id) + '_' + str(test_item_idx)
                        temp_arr1 = [test_id_ex,]
                        temp_arr2 = [item,]
                        temp_arr3 = [pin_name,]
                        #if dut_assign == 1:
                        self.test_item_dic.update(dict(zip(temp_arr1,temp_arr2)))
                        self.dpin.update(dict(zip(temp_arr1,temp_arr3)))
                        if self.cover_enable == False:
                            label = str(sample_info[2]) + '_' + str(test_id_ex) #sample_item
                        elif self.cover_enable == True:
                            label = ""
                            coor_xy = 'X' + str(sample_info[4]) + 'Y' + str(sample_info[5])
                            temp_arr = self.die_xy[coor_xy]
                            label = str(temp_arr[2])+'_' + str(test_id_ex)
                        if ('FAIL' in temp[1]) or ('OVERFLOW' in temp[1]) or ('ERROR' in temp[1]):
                            #if 'OVERFLOW' or 'ERROR' in temp[1]: temp[2] = '9999'
                            self.res[label] = self.unitTransfer(temp[2])[0] #數據儲存
                            temp_arr1 = [test_id_ex,]
                            temp_arr2 = [self.unitTransfer(temp[3])[0],]
                            self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                            temp_arr2 = [self.unitTransfer(temp[4])[0],]
                            self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                            temp_arr2 = [self.unitTransfer(temp[2])[1],]
                            self.unit.update(dict(zip(temp_arr1,temp_arr2)))
                        else: #PASS
                            self.res[label] = self.unitTransfer(temp[1])[0] #數據儲存
                            temp_arr1 = [test_id_ex,]
                            if re.search(r'\d+', temp[2]):
                                temp_arr2 = [self.unitTransfer(temp[2])[0],]
                                self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                                temp_arr2 = [self.unitTransfer(temp[3])[0],]
                                self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                            else: # Spec: None
                                temp_arr2 = [temp[2],]
                                self.hlimit.update(dict(zip(temp_arr1,temp_arr2)))
                                temp_arr2 = [temp[3],]
                                self.llimit.update(dict(zip(temp_arr1,temp_arr2)))
                            temp_arr2 = [self.unitTransfer(temp[1])[1],]
                            self.unit.update(dict(zip(temp_arr1,temp_arr2)))
                        test_item_idx += 1
                    except Exception:
                        pass
                    
    ###################### group database and write csv ######################
    def write_csv(self):
        field = ['','TestTime','Wafer','Sample','DUT','X','Y','BIN']
        #samples = sorted(die.keys()) #DUT chaos
        samples = self.die.keys()
        kitems = self.test_item_dic.keys()
        vitems = self.test_item_dic.values()
        with open(self.csv_file, 'w', newline='') as csvfile: #CSV write
            fieldnames = ['','','','','','','','Test ID'] + [item for item in kitems]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            fieldnames = ['','','','','','','','Test Name'] + [item for item in vitems]
            csv.writer(csvfile).writerow(fieldnames)
            #fieldnames = ['','','','','','','','DPIN']
            #csv.writer(csvfile).writerow(fieldnames)
            self.setting_arr_fill(csvfile, 'DPIN', self.dpin)
            self.setting_arr_fill(csvfile, 'HLimit', self.hlimit)
            self.setting_arr_fill(csvfile, 'LLimit', self.llimit)
            self.setting_arr_fill(csvfile, 'Unit', self.unit)
            fieldnames = field + [item for item in kitems]
            csv.writer(csvfile).writerow(field)
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            #writer.writeheader()
            shift_i = 0
            for i,sample in enumerate(samples):
                r = {}
                if int(self.die[sample][4])<0: #X<0, fake data (XY-99999)
                    shift_i += 1
                    continue
                for kitem,vitem in self.test_item_dic.items():
                    key = str(sample)+'_'+str(kitem) #recover key name
                    if key in self.res.keys():
                        name = field + [kitem]
                        value = [i-shift_i] + self.die[sample] + [self.res[key]]
                        r.update(dict(zip(name,value)))
                        self.res.pop(key) #delete row data , accelerate
                    elif sample in self.die.keys():
                        name = field
                        value = [i-shift_i] + self.die[sample]
                        r.update(dict(zip(name,value))) #not delete , reused
                writer.writerow(r)
            csvfile.close()
                
    def setting_arr_fill(self, csvfile, title, target_dict):
        field = ['','','','','','','',title]
        r = {}
        for kitem,vitem in self.test_item_dic.items():
            #name = field + [vitem]
            name = field + [kitem]
            value = field + [target_dict[kitem]]
            r.update(dict(zip(name,value)))

        #fieldnames = field + [item for item in self.test_item_dic.values()]
        fieldnames = field + [item for item in self.test_item_dic.keys()]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writerow(r)
        
    def shmoo_log_format(self, setting):
        if not os.path.exists(self.path_out):
            os.makedirs(self.path_out)
        shmoo_start = False
        print_flag = True
        self.result = defaultdict(list)
        shmoo_x_s = shmoo_x_e = shmoo_x_d = 0
        shmoo_y_s = shmoo_y_e = shmoo_y_d = 0
        shmoo_x_max = shmoo_y_max = 0
        shmoo_cnt = 0
        fout = open(self.csv_file, "w+")
        line_cnt = -1
        test_id = -999
        out_str = ""
        total_dut = 1
        with open(self.log_file, 'r', encoding='utf-8') as f: #大檔案儲存
            for line in f:
                line_cnt += 1
                try:
                    if not print_flag:
                        line = line.strip() #replace space and \n at top&end
                    if "Shmoo Start:" in line:
                        shmoo_start = True
                        shmoo_cnt += 1
                        self.result = {}
                        func_name = line.split(':')[1].split('"')[0]
                        if setting.get_info(func_name):
                            shmoo_x_s = Decimal(setting.get_info(func_name)["shmoo_x"][0])
                            shmoo_x_e = Decimal(setting.get_info(func_name)["shmoo_x"][1])
                            shmoo_x_d = Decimal(setting.get_info(func_name)["shmoo_x"][2])
                            shmoo_y_s = Decimal(setting.get_info(func_name)["shmoo_y"][0])
                            shmoo_y_e = Decimal(setting.get_info(func_name)["shmoo_y"][1])
                            shmoo_y_d = Decimal(setting.get_info(func_name)["shmoo_y"][2])
                            shmoo_x_max = int((shmoo_x_e - shmoo_x_s) / shmoo_x_d) + 1
                            shmoo_y_max = int((shmoo_y_e - shmoo_y_s) / shmoo_y_d) + 1
                            shmoo_list_max = shmoo_x_max * shmoo_y_max
                            tmp = (shmoo_y_e - shmoo_y_s)
                            #self.logger.info(f"func_name:{func_name}, tmp={tmp}")
                            #self.logger.info(f"func_name:{func_name}, shmoo_y_s={shmoo_y_s}, shmoo_y_e={shmoo_y_e}, shmoo_y_d={shmoo_y_d}")
                            #self.logger.info(f"func_name:{func_name}, shmoo_x_max={shmoo_x_max}, shmoo_y_max={shmoo_y_max}")
                        else:
                            shmoo_start = False
                        print_flag = False
                        continue
                    elif "Shmoo End:" in line:
                        if self.result:
                            tmp_str = "Test No." + str(shmoo_cnt) + " " + func_name
                            fout.write(tmp_str + '\n')
                            tmp_str = "      Start     Stop     Step      Org  Unit  Swp    Param     Comment\n"
                            fout.write(tmp_str)
                            tmp_x_arr = setting.get_info(func_name)["shmoo_x"]
                            tmp_str = "X: {:>8} {:>8} {:>8} {:>8}  {:4} {:7} {:<5} {}\n".format(*tmp_x_arr)
                            fout.write(tmp_str)
                            tmp_y_arr = setting.get_info(func_name)["shmoo_y"]
                            tmp_str = "Y: {:>8} {:>8} {:>8} {:>8}  {:4} {:7} {:<5} {}\n".format(*tmp_y_arr)
                            fout.write(tmp_str)
                            fout.write("\n")
                            tmp_str = setting.get_info(func_name)["shmoo_y"][4]
                            fout.write("{:<4}{}\n".format(" ", tmp_str))
                            for m in range (0, total_dut):
                                for y in range (0, shmoo_y_max, 1):
                                    for x in range (0, shmoo_x_max, 1):
                                        try:
                                            dut = 'dut' + str(m + 1)
                                            out_str = out_str + self.result[dut][x + shmoo_x_max * y]
                                        except Exception as e:
                                            self.logger.error(f"x:{x}, y:{y}, m:{m}, Exception: {type(e)} - {e}")
                                    try:
                                        tmp_str = float(tmp_y_arr[0]) + float(tmp_y_arr[2]) * y
                                        if tmp_str.is_integer():
                                            tmp_str = int(tmp_str)
                                            formatted_str = "{:>10d}".format(tmp_str)
                                        else:
                                            formatted_str = "{:>10.2f}".format(tmp_str)
                                        now_pos = ">" if float(tmp_str) == float(tmp_y_arr[3]) else " "
                                        if y % 10 == 0:
                                            now_pos += "+"
                                        else:
                                            now_pos += "|"
                                        fout.write(f"{formatted_str} {now_pos}{out_str}\n")
                                    except ValueError as e:
                                        self.logger.error(f"格式化失敗, y: {y}, tmp_y_arr: {tmp_y_arr}, 錯誤: {e}")
                                    out_str = ""
                                tmp_str = now_pos = formatted_str = tmp_str1 = tmp_str2 = ""
                                for x in range (0, shmoo_x_max, 1):
                                    i = x % 10
                                    tmp_str = float(tmp_x_arr[0]) + float(tmp_x_arr[2]) * x
                                    if i == 0:
                                        tmp_str1 += "+"
                                        if tmp_str.is_integer():
                                            tmp_str = int(tmp_str)
                                            formatted_str = "{:<4d}".format(tmp_str)
                                        else:
                                            formatted_str = "{:<4.2f}".format(tmp_str)
                                        tmp_str2 += formatted_str
                                    else:
                                        tmp_str1 += "-"
                                        tmp_str2 += " " if i >= 4 and i <= 9 else ""
                                    now_pos += "^" if float(tmp_str) == float(tmp_x_arr[3]) else " "
                                if i > 0:
                                    tmp_str2 = tmp_str2 + "     " + str(tmp_x_arr[1]) + "  " + str(tmp_x_arr[4])
                                fout.write('{:12} {}\n'.format(" ", tmp_str1))
                                fout.write('{:12} {}\n'.format(" ", now_pos))
                                fout.write('{:12} {}\n'.format(" ", tmp_str2))
                                fout.write('__________________________________________________________________\n')
                                fout.write('\n\n')
                        for i in range (4):
                            line = f.readline()
                        shmoo_start = False
                        print_flag = True
                    if shmoo_start and all(key in line for key in ("X=", "Y=")):
                        match = re.findall(r'X=(\d+),Y=(\d+)', line)
                        if match:
                            i, j = map(int, match[0])
                        test_id = line.split('[')[1].split(']')[0] #抓測項編號
                        test_id = int(test_id[5:]) #"Test 1234" -> 1234
                    elif shmoo_start and (str(test_id) in line):
                        line_part = [x for x in line.split(' ') if x != '']
                        dut = 'dut' + str(line_part[4])
                        value = int(line_part[1])
                        if dut not in self.result:
                            self.result[dut] = []
                        if value == '':
                            self.result[dut].append("X")
                        elif value == 0:
                            self.result[dut].append("P")
                        elif value == 1:
                            self.result[dut].append(".")
                        else:
                            self.logger.warning(f"There is except result: {value}")
                        test_id = -999
                    elif print_flag == True:
                        fout.write(line)
                        if "Category" in line:
                            shmoo_cnt = 0 
                    else:
                        continue
                    
                except Exception as e:
                    self.logger.error(f"Error happened at line{line_cnt}: {line}, Exception: {type(e)} - {e}")
            fout.close()
###################### main ######################
if __name__=='__main__':
    logger = setup_logger(name = "DTS", log_file = "app.log", level = "DEBUG")
    start = time() #計時
    file_time = 0
    file_last_time = start
    
    #dir_path = os.path.dirname(os.path.realpath(__file__))
    dir_path = os.path.dirname(os.path.realpath(sys.argv[0])) # 修正打包後的路徑問題
    in_dir_path = dir_path + "/IN/"
    out_dir_path = dir_path + "/OUT/"
    
    if not os.path.isdir(out_dir_path):
        os.mkdir(out_dir_path)
    all_file_name = os.listdir(in_dir_path)
    
    cover_enable = True
    
    for file in all_file_name:
        #initial_par("all")
        file_name = file[:-4]
        #file_source = open(in_dir_path + file, 'r', encoding='UTF-8')  # to avoid "encoding=cp950" issue
        #file_target = open(out_dir_path + file_name + '.csv', 'w')
        source_name = file_name + '.log'
        target_name = file_name + '.csv'
        
        yyds = ND4Cap(logger, cover_enable,in_dir_path,out_dir_path,source_name,target_name)
        yyds.collectData()
        yyds.write_csv()
        
        file_time_title = 'file_time:' + str(file) 
        file_time = time()
        time_counter = format(file_time-file_last_time)
        file_last_time = file_time
        print('file_time {}: {:.2f} s'.format(file_time_title, float(time_counter)))
        TEST = yyds.TEST
        print (TEST)
    end = time()
    time_counter = format(end-start)
    print('END {}: {:.2f} s'.format(__name__, float(time_counter)))
    #            input("Please press the Enter key to proceed")    # system pause code