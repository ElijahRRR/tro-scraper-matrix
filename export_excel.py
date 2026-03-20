import sqlite3
import pandas as pd
from pathlib import Path

def export_to_excel(db_path="tro_cases.db", output_path="tro_cases_full.xlsx"):
    print(f"Connecting to database {db_path}...")
    conn = sqlite3.connect(db_path)
    
    query = """
    SELECT 
        case_number AS "案号",
        filing_date AS "立案时间",
        brand AS "品牌",
        plaintiff AS "原告",
        law_firm AS "代理律所",
        court AS "法院",
        state AS "州",
        title AS "案件标题",
        url AS "案件链接",
        source AS "首发来源网站",
        created_at AS "入库时间"
    FROM tro_cases
    ORDER BY filing_date DESC NULLS LAST, case_number DESC;
    """
    
    print("Reading data into Pandas DataFrame...")
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    print(f"Found {len(df)} records. Exporting to Excel...")
    
    # Auto-adjust column widths roughly based on content length
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="TRO Cases")
        worksheet = writer.sheets["TRO Cases"]
        
        for idx, col in enumerate(df.columns):
            # Find the max length in the column, including the column header
            max_len = max(df[col].astype(str).map(lambda x: len(str(x))).max(), len(col))
            # Set a reasonable width bound
            width = min(max_len + 2, 60)
            worksheet.column_dimensions[chr(65 + idx)].width = width
            
    print(f"Export completed successfully: {Path(output_path).absolute()}")
    return Path(output_path).absolute()

if __name__ == "__main__":
    export_to_excel()
