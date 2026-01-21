# -*- coding: utf-8 -*-
"""

Ver 1.0.1
Claude 追加修正
- 修正 auto_set_logger 函數參數名稱錯誤
- 改進字串日誌等級處理
- 日誌檔案使用追加模式而非覆蓋模式 => 先不要，需要考慮檔案大小控管問題
- 防止重複添加 handlers
- 新增預設全域 logger 實例

Ver 1.0.0
Debug 用模組
"""

import logging

def setup_logger(name = None, level = logging.DEBUG, log_file = None):
    # 如果傳入的 level 是字符串，將其轉換為 logging 級別
    if isinstance(level, str):
        level_dict = {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
            "CRITICAL": logging.CRITICAL
        }
        level = level_dict.get(level, logging.DEBUG)
    
    # 創建 logger
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # 清除之前的 handlers 避免重複
    if logger.handlers:
        logger.handlers.clear()
        
    # 創建格式
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', '%Y-%m-%d %H:%M:%S')
    
    # 添加文件處理器
    if log_file:
        file_handler = logging.FileHandler(log_file, mode='w')  # 使用追加模式而不要覆蓋 => 先不要
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
    # 添加控制台處理器
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    
    return logger

def auto_set_logger():
    return setup_logger(name = "MyLogger", log_file = "app.log")

# 創建一個默認的全域 logger
default_logger = setup_logger(name="DefaultLogger", log_file="app.log")