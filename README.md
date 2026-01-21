About These Tools
=================

During my journey as a Test Engineer (TE), I often face various problems and challenges that require in-depth analysis and solutions. To improve efficiency and help me find answers faster, I have developed several tools to assist in my daily work.

These tools are mainly used for:
*   **Data Analysis and Automation**: Quickly processing test results and automatically generating reports to reduce the workload of manual calculations and analysis.
*   **Issue Diagnosis**: When anomalies occur during the testing process, these tools help me pinpoint the root cause more accurately, saving a lot of troubleshooting time.
*   **Efficiency Improvement**: By automating routine operations and data processing, these tools allow me to focus on more challenging aspects, thereby improving work quality.

I have open-sourced these tools here, hoping they can help other test engineers tackle similar challenges more easily.

Project Structure
-----------------

The project has been refactored into a Python package `tetool`.

```
TE-tool/
├── src/
│   └── tetool/
│       ├── core/        # Core business logic (Shmoo, Vector, Map, CSV, ADC)
│       ├── utils/       # Utility functions (Plotting)
│       └── config/      # Configuration (Logging)
├── tools/               # External scripts (Perl)
└── pyproject.toml       # Project configuration
```

Installation
------------

You can install the package in editable mode:

```bash
pip install -e .
```

Usage
-----

The package provides several CLI entry points:

*   `tetool-shmoo`: Convert DataLog to Shmoo format.
*   `tetool-vector`: Convert vector files.
*   `tetool-map`: Process wafer maps.

Example:
```bash
tetool-shmoo
```

Legacy Support
--------------
Legacy scripts have been moved or refactored but core logic remains preserved in `src/tetool`.

關於這些輔助工具
================

在擔任測試工程師（TE）的過程中，我經常面對各種問題和挑戰，需要進行深入的分析和解決問題。為了提高效率並幫助我更快地找出答案，我開發了一些輔助工具來輔助日常工作。

主要功能：
*   **分析數據和自動化流程**
*   **問題診斷**
*   **工作效率提升**

專案結構
--------

本專案已重構為 Python 套件 `tetool`。

安裝
----

```bash
pip install -e .
```
