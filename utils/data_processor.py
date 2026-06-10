import pandas as pd
import numpy as np

def process_csv(file_path, imputation_strategy='drop'):
    """
    Reads a CSV, applies cleaning, and returns a DataFrame and stats.
    imputation_strategy: 'drop', 'mean', 'median'
    """
    try:
        df = pd.read_csv(file_path, sep=';') # student-por.csv usually uses ';'
        if len(df.columns) < 2:
            df = pd.read_csv(file_path, sep=',')
            
        # Basic validation
        required_cols = ['school', 'sex', 'age', 'address', 'famsize', 'pstatus', 
                         'medu', 'fedu', 'mjob', 'fjob', 'reason', 'guardian', 
                         'traveltime', 'studytime', 'failures', 'schoolsup', 
                         'famsup', 'paid', 'activities', 'nursery', 'higher', 
                         'internet', 'romantic', 'famrel', 'freetime', 'goout', 
                         'dalc', 'walc', 'health', 'absences', 'g1', 'g2', 'g3']
        
        # We lowercase columns just in case
        df.columns = [c.lower() for c in df.columns]
        
        missing_cols = [c for c in required_cols if c not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
            
        # Keep only required for consistency
        df = df[required_cols].copy()
        
        # Handle missing values
        if imputation_strategy == 'drop':
            df.dropna(inplace=True)
        else:
            for col in df.columns:
                if df[col].isnull().any():
                    if pd.api.types.is_numeric_dtype(df[col]):
                        if imputation_strategy == 'mean':
                            df[col].fillna(df[col].mean(), inplace=True)
                        elif imputation_strategy == 'median':
                            df[col].fillna(df[col].median(), inplace=True)
                    else:
                        df[col].fillna(df[col].mode()[0], inplace=True)
                        
        stats = {
            'row_count': len(df),
            'columns': list(df.columns)
        }
        return df, stats
        
    except Exception as e:
        raise ValueError(f"Error processing CSV: {str(e)}")

def calculate_outliers(df):
    """Calculate outliers using IQR for numeric columns"""
    outliers_count = {}
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    for col in numeric_cols:
        Q1 = df[col].quantile(0.25)
        Q3 = df[col].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR
        outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)]
        if len(outliers) > 0:
            outliers_count[col] = len(outliers)
    return outliers_count

def get_feature_info(df):
    """Return dict of column info"""
    info = []
    for col in df.columns:
        dtype = str(df[col].dtype)
        unique_vals = df[col].nunique()
        if pd.api.types.is_numeric_dtype(df[col]):
            min_val = df[col].min()
            max_val = df[col].max()
        else:
            min_val = '-'
            max_val = '-'
        info.append({
            'name': col,
            'type': dtype,
            'unique': unique_vals,
            'min': min_val,
            'max': max_val
        })
    return info
