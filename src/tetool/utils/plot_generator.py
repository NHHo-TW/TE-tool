# -*- coding: utf-8 -*-
"""
Created on Tue Apr 25 08:57:56 2023

@author: 904656

ver 1.6.0
參數導入 json 化

ver 1.5
main code 加入矩陣代入所有變數

ver 1.4
導入分 site 功能, 預設0代表不分site

ver 1.3
1. 新增 / 刪減 BIN
2. 處理異常數值 , ex '-'

ver 1.2
1. 考慮沒有 spec 輸入的情況
2. 檔名變成 時間+名稱
3. 輸出 4分位 / +-n*sigma 的CSV
4. all bin 改為 -1 , 避免衝到 END Flow

ver 1.1
繪製 ADC rawdata 的分布圖 , 
1. 每個ADC的最大最小值/四分位數
2. 每個Sample的ADC數值
(fx,fy)為子圖數量可調整 , 其餘設定於最下方 main program
"""

###############################################################################
from datetime import datetime
from matplotlib import pyplot as plt
from pandas import read_csv, concat, ExcelWriter, to_numeric
from pathlib import Path
import os
(fx,fy) = (2,3) #subplot setting
###############################################################################

########## get path name ##########
# 獲取當前檔案的路徑
current_file_path = os.path.dirname(os.path.abspath(__file__))
# 獲取當前檔案所在的資料夾名稱
folder_name = os.path.basename(current_file_path)
print("當前檔案所在的資料夾名稱:", folder_name)

########## clean data ##########
def get_data(filename,targetBins=[-1], removeBins=[], dut=0):
    df = read_csv(filename)
    
    if (dut!=0):
        df = df[df["DUT"].isin([dut])]

    # if (targetBin != -1):
    #     df = df[df["BIN"] == targetBin]
    targetBins = set(targetBins)
    if (-1 in targetBins):
        df = df #all
    else:
        df = df[df["BIN"].isin(targetBins)]

    removeBins = set(removeBins)
    removeBins.discard(-1) #不可能全刪
    df = df[~df["BIN"].isin(removeBins)] 

    ###########################################################################
    #drop_idx = df[(df["ADC0"] > 200) | (df["ADC21"] > 200) | (df["ADC120"] > 200) | (df["ADC137"] > 200) ].index
    #fail_die = df.loc[drop_idx]
    #csv_name = "FAIL_"+filename
    #fail_die.to_csv(csv_name)
    ###########################################################################
    #df.drop(drop_idx, inplace=True)
    sample_no = df["Sample"]
    adc_value = df.iloc[:,8:] #ND4
    #adc_value = df.iloc[:,7:] #ST6730
    
    adc_value = adc_value.apply(to_numeric, errors = 'coerce') #異常數值
    adc_value = adc_value.dropna(axis=0, how='all') #ignore
    adc_value = adc_value.astype('float64') #強轉型
    
    return (adc_value,sample_no)

########## adc - value ##########
def ADC_Value(adc_value,spec,time_name):
    # data X
    number = [i for i in range(adc_value.shape[1])]
    # data Y
    adc_mean_value = adc_value.mean(axis=0)
    adc_max_value = adc_value.max(axis=0)
    adc_min_value = adc_value.min(axis=0)
    if (spec!=0):
        upper = [spec[0] for i in range(len(adc_mean_value))]
        lower = [spec[1] for i in range(len(adc_mean_value))]

    q25 = adc_value.quantile(q=0.25,axis=0)
    q50 = adc_value.quantile(q=0.5,axis=0)
    q75 = adc_value.quantile(q=0.75,axis=0)
    q90 = adc_value.quantile(q=0.90,axis=0)
    
    # plot
    fig, ax = plt.subplots(2,1)
    # mean-max-min
    ax[0].plot(number,adc_mean_value,c="red",label="mean")
    ax[0].plot(number,adc_max_value,c="blue",label="max")
    ax[0].plot(number,adc_min_value,c="blue",label="min")
    if (spec!=0):
        ax[0].plot(number,upper,c="black",linestyle="--",label="upper")
        ax[0].plot(number,lower,c="black",linestyle="--",label="lower")
    ax[0].set_xlabel("adc number")
    ax[0].set_ylabel("adc value")
    ax[0].grid()
    ax[0].legend(loc="upper right")
    # quartile
    ax[1].plot(number,q25,c="green",label="quant 25%")
    ax[1].plot(number,q50,c="red",label="quant 50%")
    ax[1].plot(number,q75,c="blue",label="quant 75%")
    ax[1].plot(number,q90,c="purple",label="quant 90%")
    if (spec!=0):
        ax[1].plot(number,upper,c="black",linestyle="--",label="upper")
        ax[1].plot(number,lower,c="black",linestyle="--",label="lower")
    ax[1].set_xlabel("adc number")
    ax[1].set_ylabel("adc value")
    ax[1].grid()
    ax[1].legend(loc="upper right")
    plt.tight_layout()
    
    # save figure
    png_name = time_name+".png"
    plt.savefig(png_name,dpi=300)
    #plt.show()
    plt.close()

########## sample - value ##########
def Sample_Value(sample_no,adc_value,spec,time_name):
    number = [i for i in range(adc_value.shape[1])]
    if (spec!=0):
        upper = [spec[0] for i in range(len(sample_no))]
        lower = [spec[1] for i in range(len(sample_no))]
    
    n = fx*fy
    subplot_cnt = 0 #calculate subplot index ax[i,j]
    for idx in range(0,len(number),10):
        # ADC 10 in group
        start = idx
        if (idx+10) >= len(number):
            end = len(number)
        else:
            end = idx + 10
        
        # create figure
        if (subplot_cnt)%n==0: #create
            first = idx
            fig, ax = plt.subplots(fy,fx)
            plt.rc("legend", fontsize=4)
            plt.tight_layout()
            plt.suptitle('X- sample index / Y- adc value', fontsize=8)
            subplot_cnt = 0
        
        # calculate ax[i,j]
        j = subplot_cnt//fy
        i = subplot_cnt%fy
        
        # plot line
        for x in range(start,end):
            ax[i,j].plot(sample_no,adc_value.iloc[:,x],linewidth=0.5)
        lab = "ADC"+str(start)+"~"+str(end-1)
        if (spec!=0):
            ax[i,j].plot(sample_no,upper,c="black",linestyle="--")
            ax[i,j].plot(sample_no,lower,c="black",linestyle="--",label=lab)
        #ax[i,j].set_xlabel(xlabel="ADC"+str(start)+"~"+str(end-1), fontsize=6)
        ax[i,j].legend(loc="upper right")
        
        # save figure
        if (subplot_cnt+1)%n==0: #save
            png_name = time_name+"_("+str(first)+").png"
            plt.savefig(png_name,dpi=300)
            #plt.show()
            
        subplot_cnt += 1
    
    if (subplot_cnt)%n!=0: #one more figure if (subplot_cnt)%n!=0
        png_name = time_name+"_("+str(first)+").png"
        plt.savefig(png_name,dpi=300)
        #plt.show() #sc.
    
    plt.close("all")

########## plot ##########
def plot_rawdata(chdir, filename, Bins=[[-1],[]], spec=0, dut=0):
    (adc_value, sample_no) = get_data(filename, Bins[0], Bins[1], dut)
    
    # PNG filename
    t = datetime.now() 
    time = t.strftime("%H%M%S")
    names = filename.split('_')
    names.pop(-1)
    new_name = '_'.join(names)
    time_name = time + ' ' + new_name
    if (dut!=0):
        time_name = time_name + '_site' + str(dut)
    
    #---------- V1.0.5 BAK ----------#
    ## add folder
    #sub_path = "./"+chdir
    #if not os.path.isdir(sub_path):
    #    os.mkdir(chdir)
    #os.chdir(sub_path)
    #--------------------------------#

    # 使用 pathlib
    output_dir = Path.cwd() / chdir
    output_dir.mkdir(exist_ok=True)
    
    # 切換到輸出目錄
    original_dir = Path.cwd()
    os.chdir(output_dir)

    ##ADC_Value(adc_value, spec, time_name) # Disable temp.
    ##Sample_Value(sample_no, adc_value, spec,time_name)
    
    #os.chdir('../')
    os.chdir(original_dir)

    return adc_value #for csv

########## calculate ##########
def cnt_sigma(adc_df,n=3):
    avg = adc_df.mean(axis=0)
    std = adc_df.std(axis=0)
    upper = avg + n*std
    lower = avg - n*std
    match_num = ((adc_df<=upper)&(adc_df>=lower)).sum(axis=0) #True/False用sum
    all_num = adc_df.count(axis=0)
    return (match_num/all_num)

def cal_rawdata(adc_df):
    
    df_dict = {
        "avg":  adc_df.mean(axis=0),
        "std":  adc_df.std(axis=0),
        "max":  adc_df.max(axis=0),
        "min":  adc_df.min(axis=0),
        "q25":  adc_df.quantile(q=0.25,axis=0),
        "q50":  adc_df.quantile(q=0.5,axis=0),
        "q75":  adc_df.quantile(q=0.75,axis=0),
        "q90":  adc_df.quantile(q=0.90,axis=0),
        "sig1": cnt_sigma(adc_df,1),
        "sig2": cnt_sigma(adc_df,2),
        "sig3": cnt_sigma(adc_df,3),
        "sig4": cnt_sigma(adc_df,4),
        "sig5": cnt_sigma(adc_df,5),
        "sig6": cnt_sigma(adc_df,6),
        "sig7": cnt_sigma(adc_df,7)
    }
    
    df = concat(list(df_dict.values()), axis=1)
    df = df.set_axis(list(df_dict.keys()), axis=1)
    
    return df

########## group ##########
def auto_create(filename,tarBin={"all bin":[[-1],[]]},spec=0,dut=0):
    
    t = datetime.now() 
    time = t.strftime("%H%M%S")
    add_name = '_analyze_'+time+'.xlsx'
    if (dut!=0):
        add_name = '_site' + str(dut) + add_name
    
    if not os.path.isdir("./_analyze"):
        os.mkdir("_analyze")
    #excel_file = "./_analyze/" + filename.replace('_datalog.csv',add_name)
    excel_file = filename.replace('_datalog.csv',add_name)
    xlsx = ExcelWriter(excel_file)
    
    for k,v in tarBin.items():
        if len(v)==1:
            v.append([])
        elif len(v)==0:
            v = [[-1],[]]
        adc_value = plot_rawdata(k,filename,v,spec,dut)
        df = cal_rawdata(adc_value)
        df.to_excel(xlsx, sheet_name=k)
        
    #xlsx._save() #Execl開啟異常
    xlsx.close()

###############################################################################
########### main program ###########
if __name__=='__main__':

    filename = [
        #"D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT_1_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT_2_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT_3_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT_4_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT1_AFE_IQ_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT2_AFE_IQ_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT3_AFE_IQ_datalog.csv",
        #    "D:\ToolProject\data\PA0407A_GFNL921-F4_CP2\ADC_SHORT4_AFE_IQ_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\RAWDATA_YIN00_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\RAWDATA_YIN01_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\RAWDATA_YIN10_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\RAWDATA_YIN11_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN00_diff_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN00_MAX_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN00_MIN_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN01_diff_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN01_MAX_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN01_MIN_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN10_diff_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN10_MAX_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN10_MIN_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN11_diff_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN11_MAX_datalog.csv",
            r"D:\ToolProject\data\PA0407A_GFNL921-F4_CP6\TP_ADC_NOISE_YIN11_MIN_datalog.csv",
    ]

    spec = [
        #[150, 1],
        #[150, 1],
        #[150, 1],
        #[150, 1],
        #[4600000, 1],
        #[4600000, 1],
        #[4600000, 1],
        #[4600000, 1],
        [2500, 1],
        [2500, 1],
        [2500, 1],
        [2500, 1],
        [150, 1],
        [2500, 1],
        [2500, 1],
        [150, 1],
        [2500, 1],
        [2500, 1],
        [150, 1],
        [2500, 1],
        [2500, 1],
        [150, 1],
        [2500, 1],
        [2500, 1],
    ]

    tarBin = [
        #{"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
        #    {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]},
            {"all bin_noOS": [[-1], [81, 82, 85]], "O bin": [[0], []], "X bin": [[], []]}
    ]

    if not (len(filename) == len(tarBin) == len(spec)):
        raise ValueError("filename, tarBin, and spec must have the same length")

    for k, (fn, tb, sp) in enumerate(zip(filename, tarBin, spec)):
        for i in range(1): #0,1= site-1, 2=site-2
            auto_create(fn, tb, sp, i)