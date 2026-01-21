# -*- coding: utf-8 -*-
"""
Created on Thu Apr  6 18:03:03 2023

@author: 904656

ver1.10.1
修正 auto_create 內的 file_name 取值方式，改成去除路徑的方式

ver1.10 SC.
支援 合併指定log 資料

ver1.9
支援 S100 csv 資料

ver1.7
支援 multi-site
sample 衝突 -> key 改成 sampleXY
sort error : sc. line 150 //if ('TP: ADC' in item):// -> 'TP: ADC'

ver1.6
ADCn sort by strnum_sort()

ver1.5
模組化並把setting置底
自動產生資料夾名稱

ver1.4
符合 OU2 dlg
數據擷取從TestID下一行
處理Test item定義問題, 往後建議公訂標準

ver1.3
BIN 自動-1
刪除 x<0

ver1.2
從 Category 擷取 BIN
{res} 改為只存數值, info 由 {die} 取值
FAIL 改取數值 (靠BIN判斷)

ver1.1
擷取 ADC 的 Value
時間降到 10~15s 左右
issue : 未導入BIN ?
"""

###############################################################################
from collections import defaultdict
from csv import DictWriter
from os import getcwd, chdir, makedirs
from os import path as os_path
from re import split, search
###############################################################################

def itemTransfer(item):
    names = [x for x in item.split(':') if x != '']
    new_item_name = names[-1].replace(' ', '_')
    cnt = 0
    for i, s in enumerate(new_item_name):
        if (cnt==i) and (s=='_'):
            cnt += 1
        else:
            break
    new_item_name = new_item_name[cnt:]
    return new_item_name

# str+num sort by num
def strnum_sort(data):
    str_dict = defaultdict(list)

    try:
        for d in data:
            idx = split("(\d+)",d) #get number
            r = idx[1]+split(idx[1],d)[1] #num to end
            str_dict[int(r)].append(d)
    except:
        return data #without num end ex:I2C
    sort_key = sorted(list(str_dict.keys()))

    r = []
    for sk in sort_key:
        r += str_dict[sk]
    return r




###################### collect data ######################

def collectData(log_file):
    multi_site = defaultdict(list)  # { DUT : [all_info] }, 每輪 site 暫存
    die = defaultdict(list)         # { sample : [all_info] }, 整個log內累計
    res = defaultdict(list)         # { sample_X_Y_ADC item : value }, 對應die sample解析
    all_info = [] # 0:datetime / 1:wafer / 2:sample / 3:Dut / 4:X / 5:Y ( / 6:BIN )
    dut_assign = 0 # result dut
    dut_context_flag = False
    cat_context_flag = False
    judge_context_flag = False
    judge_context_idx = 0

    with open(log_file, 'r', encoding='utf-8') as f: #大檔案儲存
        for line in f:
            line = line.strip() #replace space and \n at top&end

            # datetime
            if 'ADVANTEST DataLog' in line:
                all_info = [line.replace(' ADVANTEST DataLog: ','').replace('*','').replace('\n','')]
                multi_site = {}
                judge_context_flag = False
                judge_context_idx = 0
                continue
                
            # wafer / sample
            if 'Wafer Name' in line:
                info = [x for x in line.split(' ') if x != '']
                all_info += [info[3],int(info[-1])]
                continue

            # dut
            if ('DUT' in line) and ('X' in line) and ('Y' in line):
                dut_context_flag = 1 #next line
                continue
            elif (dut_context_flag):
                temp = [x for x in line.split(' ') if x != '']
                if (temp): #DUT X Y
                    dut_assign = int(temp[0]) #get dut no
                    multi_site[dut_assign] = all_info + temp
                    all_info[2] = all_info[2]-1 #next: sample-1
                else: #space line
                    dut_context_flag = False
                continue
            
            # bin
            if ('DUT :' in line) and (not cat_context_flag):
                cat_context_flag = True
                temp = [x for x in line.split(' ') if x != '']
                dut_assign = int(temp[-1]) #get dut no
            elif ('Category' in line): #包含 1 site, dut_assign=1
            # elif ('Category' in line) and cat_context_flag:
                temp = [x for x in line.split(' ') if x != '']
                try:
                    BIN = int(temp[-1])-1 #bin-1
                except:
                    BIN = 0
                if dut_assign in multi_site.keys(): #always max cat
                    sample_info = multi_site[dut_assign]
                    sample_X_Y = str(sample_info[2])+'X'+sample_info[4]+'Y'+sample_info[5]
                    die[sample_X_Y] = sample_info + [BIN]
                continue
            elif (line=='') and cat_context_flag:
                cat_context_flag = False
                continue
            
            # judge value
            if line[0:10] == '**********': #加速判定
                judge_context_idx = 0
                item = line.split('"')[1] #抓測項名稱
                #if ('ADC' in item):
                if ('TP: ADC' in item):
                    label = itemTransfer(item)
                    judge_context_flag = True #測項數據起始
            elif (judge_context_flag) and (line==''):
                judge_context_flag = False #測項數據結束
                judge_context_idx = 0 #idx歸零
            elif (judge_context_flag) and (line[0:6]=='TestID'):
                judge_context_idx += 1 #遇到 TestID 行數開始計算

            elif (judge_context_flag) and (judge_context_idx>0):
                data = [x for x in line.split(' ') if x != '']
                if data[0].isdigit(): #確認是 jduge value
                    dut_assign = int(data[-1]) #get dut no
                    sample_info = multi_site[dut_assign]
                    sample_label = str(sample_info[2])+'X'+sample_info[4]+'Y'+sample_info[5]+'_'+label
                    if data[1].isdigit():
                        res[sample_label] = data[1] #數據儲存
                    else: #result FAIL
                        res[sample_label] = data[2] #數據儲存
                judge_context_idx += 1 #行數累加
            
            


    ### group database and write csv ###
    target_adc_num = set()
    target_item = []
    for key in res.keys():
        s = key.split('_')
        target_adc_num.add(s[1])
        item_list = [il for il in s[2:]]
        target_item.append('_'.join(item_list))

    target_sample = list(die.keys()) #sample
    target_adc_num = strnum_sort(target_adc_num) #ver1.6 修正排序
    target_item = list(set(target_item))

    result_dict = {
        'res': res,
        'die': die,
        'target_sample': target_sample,
        'target_adc_num': target_adc_num,
        'target_item': target_item
    }

    return result_dict

def collectData_YTEC(log_file):
    import csv
    multi_site = defaultdict(list)  # { DUT : [all_info] }, 每輪 site 暫存
    die = defaultdict(list)         # { sample : [all_info] }, 整個log內累計
    res = defaultdict(list)         # { sample_X_Y_ADC item : value }, 對應die sample解析
    with open(log_file, "r", newline="") as csvfile:
        reader = csv.reader(csvfile)
        for _ in range(12):
            next(reader)
        row = next(reader)
        item_dict = defaultdict(list)
        for i, item in enumerate(row):
            if  search(r'TP:\s*ADC', item):
                label = itemTransfer(item)
                item_dict[i] = label.rstrip("()")
                
        for row in reader:
            dut_assign = int(row[1]) #get dut no
            multi_site[dut_assign] = ["", ""] + [cell.strip() for cell in row[:5]] # 0:datetime / 1:wafer / 2:sample / 3:Dut / 4:X / 5:Y ( / 6:BIN )
            sample_info = multi_site[dut_assign]
            sample_X_Y = str(sample_info[2]) + 'X' + sample_info[4] + 'Y' + sample_info[5]
            die[sample_X_Y] = sample_info
            
            for i, cell in enumerate(row):
                if i in item_dict.keys():
                    sample_label = str(sample_info[2]) + 'X' + sample_info[4] + 'Y' + sample_info[5] + '_' + item_dict[i]
                    res[sample_label] = "" if "NA" in cell else cell #數據儲存
                    
    ### group database and write csv ###
    target_adc_num = set()
    target_item = []
    for key in res.keys():
        s = key.split('_')
        target_adc_num.add(s[1])
        item_list = [il for il in s[2:]]
        target_item.append('_'.join(item_list))

    target_sample = list(die.keys()) #sample
    target_adc_num = strnum_sort(target_adc_num) #ver1.6 修正排序
    target_item = list(set(target_item))

    result_dict = {
        'res': res,
        'die': die,
        'target_sample': target_sample,
        'target_adc_num': target_adc_num,
        'target_item': target_item
    }
    
    return result_dict

def write_csv(item,sample,num,res,die):
    csv_name = item+'_datalog.csv'
    field = ['','TestTime','Wafer','Sample','DUT','X','Y','BIN']
    with open(csv_name, 'w', newline='') as csvfile: #CSV write
        fieldnames = field + [n for n in num]
        writer = DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        shift_i = 0
        for i,s in enumerate(sample):
            r = {}
            if int(die[s][4])<0: #X<0
                shift_i += 1
                continue
            for n in num:
                key = s+'_'+n+'_'+item #recover key name
                if key in res.keys():
                    name = field + [n]
                    value = [i-shift_i] + die[s] + [res[key]]
                    r.update(dict(zip(name,value)))
                    res.pop(key) #delete row data , accelerate
                elif s in die.keys():
                    name = field
                    value = [i-shift_i] + die[s]
                    r.update(dict(zip(name,value))) #not delete , reused
            writer.writerow(r)


def auto_create(log_file, tester_type='ND'):
    # get data and unpack
    if tester_type == 'ND':
        res_dict = collectData(log_file)
    elif tester_type == 'S100':
        res_dict = collectData_YTEC(log_file)
        
    target_item = res_dict['target_item']
    target_sample = res_dict['target_sample']
    target_adc_num = res_dict['target_adc_num']
    res = res_dict['res']
    die = res_dict['die']
    
    # change folder
    now_path = getcwd().replace('\\','/')
    path_list = log_file.split('.')
    file_name = os_path.basename(path_list[0])
    folder_name = now_path + '/' + file_name
    
    if os_path.exists(folder_name): #資料夾衝突
        folder_name = folder_name + '_(1)'
        i = 1
        while os_path.exists(folder_name):
            past_idx = '_('+str(i)+')'
            new_idx = '_('+str(i+1)+')'
            i = i + 1
            folder_name = folder_name.replace(past_idx,new_idx)

    makedirs(folder_name)
    chdir(folder_name)
    
    # create
    for ti in target_item:
        write_csv(ti,target_sample,target_adc_num,res,die)
    
    # recover path
    chdir(now_path)


def merge_log_files(file_names, output_file):
    log_files = [filename for filename in file_names if filename.endswith(".log")]

    global merge_enb

    if len(log_files) > 1:
        print(f"發現多於一個的 .log 檔案，進行合併...")

        with open(output_file, 'w') as output:
            for log_file in log_files:
                print(f"正在合併檔案：{log_file}")

                # 讀取檔案內容並寫入到輸出檔案
                with open(log_file, 'r') as file:
                    output.write(file.read() + "\n\n")  # 每個檔案之間加入空行

        merge_enb = 1
        print("合併完成，輸出檔案為：{output_file}")
    else:
        merge_enb = 0
        print("沒有多於一個的 .log 檔案，不進行合併。")

    return merge_enb

###############################################################################
########### main program ###########
if __name__=='__main__':
    main()

def main():
    tester_type = 'ND' # ND/S100
    merge_enb = 0
    
    from time import time

    if tester_type == 'S100':
        file_names = [
            'Example.log'
        ]

    if tester_type == 'ND':
        # Default to checking current directory or specific examples
        # file_names_base = [
        #     r'D:\ToolProject\data\PA0407A_GFNL921-F4_CP2.log',
        #     r'D:\ToolProject\data\PA0407A_GFNL921-F4_CP3.log',
        #     r'D:\ToolProject\data\PA0407A_GFNL921-F4_CP6.log',
        # ]
        cwd = os.getcwd()
        file_names_base = [f for f in os.listdir(cwd) if f.endswith('.log')]
        if not file_names_base:
             # Fallback or empty if no logs found in CWD
             print(f"No .log files found in {cwd}")
             file_names_base = []

        # 指定輸出檔案名稱
        file_names = []
        file_names_output = "merge.log"
        
        if merge_enb == 1:
            merge_log_files(file_names_base, file_names_output)
            file_names.append(file_names_output)

        if merge_enb == 0:
            file_names = file_names_base
    
    for fn in file_names:
        t0 = time() #計時
        print(' => ', fn)
        # Check if file exists before processing
        if os.path.exists(fn):
            auto_create(fn, tester_type)
        else:
            print(f"File not found: {fn}")
        t1 = time()
        time_counter = format(t1-t0)
        print('END : {:.2f} s'.format(float(time_counter)))


