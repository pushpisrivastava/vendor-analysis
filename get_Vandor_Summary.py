import sqlite3
import pandas as pd
import logging
from ingestion_db import ingest_db

logging.basicConfig(
    filename='logs/get_Vandor_Summary.log',
    level=logging.DEBUG, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    filemode="a"
)

def Create_Vandor_Summary(conn):
    '''This function will merge the different table to get the overall summary and add new columns to the Vandor table.'''
    Vandor_Sales_Summary = pd.read_sql_query("""
    WITH freight_summary AS (
        SELECT 
            VendorNumber,
            SUM(Freight) AS FreightCost
        FROM vendor_invoice 
        GROUP BY VendorNumber
    ),
    Purchase_summary AS (
        SELECT
            p.VendorNumber, 
            p.VendorName, 
            p.Brand,
            p.Description, 
            p.PurchasePrice, 
            pp.Volume,
            pp.Price AS ActualPrice,
            SUM(p.Quantity) AS TotalQuantity, 
            SUM(p.Dollars) AS TotalPurchaseDollars
        FROM purchases p
        JOIN purchase_prices pp 
            ON p.Brand = pp.Brand
        WHERE p.PurchasePrice > 0
        GROUP BY 
            p.VendorNumber, 
            p.VendorName, 
            p.Brand,
            p.Description, 
            p.PurchasePrice, 
            pp.Volume,
            pp.Price
    ),
    Sales_summary AS (
        SELECT
            VendorNo,
            Brand,
            SUM(SalesDollars) AS TotalsalesDollars,
            SUM(SalesPrice) AS TotalSalesPrice,
            SUM(SalesQuantity) AS TotalSalesQuantity,
            SUM(ExciseTax) AS TotalExciseTax
        FROM sales    
        GROUP BY VendorNo, Brand
    )
    SELECT
        ps.VendorNumber,
        ps.VendorName,
        ps.Brand,
        ps.Description, 
        ps.PurchasePrice,
        ps.ActualPrice,
        ps.Volume,
        ps.TotalQuantity,
        ps.TotalPurchaseDollars,
        ss.TotalSalesQuantity,
        ss.TotalsalesDollars,
        ss.TotalSalesPrice,
        ss.TotalExciseTax,
        fs.FreightCost
    FROM Purchase_summary ps
    LEFT JOIN Sales_summary ss
        ON ps.VendorNumber = ss.VendorNo 
        AND ps.Brand = ss.Brand
    LEFT JOIN freight_summary fs
        ON ps.VendorNumber = fs.VendorNumber
    ORDER BY ps.TotalPurchaseDollars DESC;
    """, conn)
    return Vandor_Sales_Summary



def clean_data(df):
    '''This function will clean the data by removing rows with NaN values in specific columns.'''
    global Vandor_Sales_Summary
    #changing data types to float
    df['Volume'] = df['Volume'].astype('float')

    # fill missing value to 0
    df.fillna(0, inplace=True)

    #Removing space from category columns
    df['VendorNumber'] = df['VendorNumber'].str.strip()
    df['Description'] = df['Description'].str.strip()

    #Creating new columns
    Vandor_Sales_Summary['GrossProfit'] = Vandor_Sales_Summary['TotalsalesDollars'] - Vandor_Sales_Summary['TotalPurchaseDollars']
    Vandor_Sales_Summary['ProfitMargin'] = (Vandor_Sales_Summary['GrossProfit'] / Vandor_Sales_Summary['TotalsalesDollars'])*100
    Vandor_Sales_Summary['StockTurnover'] = Vandor_Sales_Summary['TotalSalesQuantity'] / Vandor_Sales_Summary['TotalQuantity']
    Vandor_Sales_Summary['SalestoPurchaseRatio'] = Vandor_Sales_Summary['TotalsalesDollars'] / Vandor_Sales_Summary['TotalPurchaseDollars']


    return df

if __name__ == "__main__":
    #creating database connection
    conn = sqlite3.connect('inventray.db')
    logging.info("Creating Vandor Summary")
    summary_df = Create_Vandor_Summary(conn)
    logging.info(summary_df.head())

    logging.info("Cleaning dat...")
    clean_df = clean_data(summary_df)
    logging.info(clean_df.head())

    logging.info("Ingesting data to database...")
    ingest_db(clean_df, 'Vandor_Sales_Summary', conn)
    logging.info("completed")
    conn.close()