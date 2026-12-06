import os
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import plotly.express as px

RAW_DATA_PATH = os.path.join('data', 'Jan_2023.csv')
CLEAN_DATA_PATH = os.path.join('data', 'cleaned_grd03.csv')
STATIC_OUT = os.path.join('outputs', 'static')
ANIM_OUT = os.path.join('outputs', 'animations')
TABLE_OUT = os.path.join('outputs', 'tables')


def ensure_dirs():
    for folder in [STATIC_OUT, ANIM_OUT, TABLE_OUT, 'data']:
        os.makedirs(folder, exist_ok=True)


def load_data(filepath=RAW_DATA_PATH):
    """Stage 1: Load CSV and validate required GRD-03 columns."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Dataset not found at {filepath}. Place your CSV in the data/ folder.")
    df = pd.read_csv(filepath)
    required_cols = ['Timestamp', 'MG-LV-MSB_Frequency', 'GE_Active_Power']
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    return df

def standardize_data(df):
    """Stage 2: Parse timestamps, convert numeric units, and log conversion failures."""
    df = df.copy()
    df = df.rename(columns={
        'Timestamp': 'timestamp',
        'MG-LV-MSB_Frequency': 'frequency_hz',
        'GE_Active_Power': 'load_mw'
    })
    initial_rows = len(df)
    df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
    df['frequency_hz'] = pd.to_numeric(df['frequency_hz'], errors='coerce')
    df['load_mw'] = pd.to_numeric(df['load_mw'], errors='coerce')

    conversion_failures = int(df[['timestamp', 'frequency_hz', 'load_mw']].isna().sum().sum())
    df = df.dropna(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)

    # Derive comparison groups: Peak Hours (08:00-20:00) vs Off-Peak Hours
    df['period_group'] = np.where(df['timestamp'].dt.hour.between(8, 20), 'Peak Hours', 'Off-Peak Hours')
    return df, {'initial_rows': initial_rows, 'conversion_failures': conversion_failures}

def filter_data(df):
    """Stage 3: Apply unique subset filter (January 1-7, 2023 microgrid window)."""
    # Keep only the core columns needed for GRD-03 so the preview table is clean
    cols_to_keep = ['timestamp', 'frequency_hz', 'load_mw', 'period_group']
    filtered_df = df[cols_to_keep].copy()

    # Filter to a specific 7-day period (Jan 1 to Jan 7, 2023)
    start_date = pd.Timestamp('2023-01-01')
    end_date = pd.Timestamp('2023-01-08')
    filtered_df = filtered_df[
        (filtered_df['timestamp'] >= start_date) & (filtered_df['timestamp'] < end_date)
    ].reset_index(drop=True)

    if filtered_df.empty:
        raise ValueError("Filter produced an empty dataset subset.")

    filter_info = {
        'after_filter_rows': len(filtered_df),
        'filter_rule': 'January 1–7, 2023 Microgrid Bus Telemetry (MG-LV-MSB Frequency vs. GE Active Power)'
    }
    return filtered_df, filter_info

def clean_data(df):
    """Stage 4: Drop duplicates, handle missing values, and flag IQR outliers."""
    df = df.copy()
    before_dedup = len(df)
    df = df.drop_duplicates(subset=['timestamp'])
    duplicates_removed = before_dedup - len(df)

    missing_before = int(df[['frequency_hz', 'load_mw']].isna().sum().sum())
    df = df.dropna(subset=['frequency_hz', 'load_mw']).reset_index(drop=True)

    # Flag physical sensor anomalies outside plausible 45-65 Hz range
    invalid_mask = (df['frequency_hz'] < 45.0) | (df['frequency_hz'] > 65.0)
    invalid_removed = int(invalid_mask.sum())
    df = df[~invalid_mask].reset_index(drop=True)

    if len(df) < 5:
        raise ValueError("Insufficient valid observations remaining after cleaning.")

    # IQR Outlier flagging (kept in dataset for engineering interpretation)
    q1, q3 = np.percentile(df['frequency_hz'].to_numpy(), [25, 75])
    iqr = q3 - q1
    lower_fence, upper_fence = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    df['is_outlier'] = (df['frequency_hz'] < lower_fence) | (df['frequency_hz'] > upper_fence)

    df.to_csv(CLEAN_DATA_PATH, index=False)
    cleaning_summary = {
        'duplicates_removed': duplicates_removed,
        'missing_rows_dropped': missing_before,
        'invalid_values_removed': invalid_removed,
        'iqr_outliers_flagged': int(df['is_outlier'].sum()),
        'iqr_fences_hz': [round(float(lower_fence), 5), round(float(upper_fence), 5)],
        'final_row_count': len(df)
    }
    return df, cleaning_summary


def _num_stats(arr):
    """Compute sample statistics using NumPy (ddof=1)."""
    arr = np.asarray(arr, dtype=float)
    n = len(arr)
    mean_val = float(np.mean(arr))
    median_val = float(np.median(arr))
    std_val = float(np.std(arr, ddof=1))
    var_val = float(np.var(arr, ddof=1))
    q1, q3 = np.percentile(arr, [25, 75])
    iqr_val = float(q3 - q1)
    # Adjusted Fisher-Pearson sample skewness
    skew_val = float((n / ((n - 1) * (n - 2))) * np.sum(((arr - mean_val) / std_val) ** 3)) if n > 2 and std_val > 0 else 0.0
    return {
        'count': n,
        'mean': round(mean_val, 5),
        'median': round(median_val, 5),
        'std': round(std_val, 5),
        'variance': round(var_val, 6),
        'iqr': round(iqr_val, 5),
        'range': round(float(np.max(arr) - np.min(arr)), 5),
        'skewness': round(skew_val, 4)
    }


def compute_statistics(df):
    """Stage 5: Compute descriptive, distribution, correlation, and group stats."""
    freq = df['frequency_hz'].to_numpy()
    load = df['load_mw'].to_numpy()

    pearson_r = float(np.corrcoef(freq, load)[0, 1]) if np.std(freq) > 0 and np.std(load) > 0 else 0.0

    groups = {}
    for grp_name, grp_df in df.groupby('period_group'):
        groups[grp_name] = _num_stats(grp_df['frequency_hz'].to_numpy())

    return {
        'frequency_hz': _num_stats(freq),
        'load_mw': _num_stats(load),
        'pearson_r': round(pearson_r, 4),
        'groups': groups
    }


def generate_visualizations(df):
    """Stage 6: Export 3 static PNG charts and 2 playable Plotly HTML animations."""
    ensure_dirs()

    # 1. Static Graph 1: Frequency Distribution Histogram
    plt.figure(figsize=(8, 4.5))
    plt.hist(df['frequency_hz'], bins=30, color='#1b4332', edgecolor='white')
    plt.axvline(df['frequency_hz'].mean(), color='#d97706', linestyle='--', label='Mean Frequency (Hz)')
    plt.title('GRD-03: Grid Frequency Distribution')
    plt.xlabel('Grid Frequency (Hz)')
    plt.ylabel('Observation Count')
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(STATIC_OUT, 'fig1_freq_hist.png'), dpi=150)
    plt.close()

    # 2. Static Graph 2: Group Comparison Boxplot (Peak vs Off-Peak)
    plt.figure(figsize=(8, 4.5))
    groups = [g['frequency_hz'].values for _, g in df.groupby('period_group')]
    labels = [name for name, _ in df.groupby('period_group')]
    plt.boxplot(groups, tick_labels=labels, patch_artist=True, boxprops=dict(facecolor='#74c69d')) #74c69d'))
    plt.title('GRD-03: Grid Frequency Variability by Operating Period')
    plt.ylabel('Grid Frequency (Hz)')
    plt.tight_layout()
    plt.savefig(os.path.join(STATIC_OUT, 'fig2_group_boxplot.png'), dpi=150)
    plt.close()

    # 3. Static Graph 3: Frequency vs Active Load Scatter Plot
    plt.figure(figsize=(8, 4.5))
    plt.scatter(df['load_mw'], df['frequency_hz'], alpha=0.5, color='#2d6a4f', s=18)
    plt.title('GRD-03: Grid Frequency vs. System Load')
    plt.xlabel('System Load (MW)')
    plt.ylabel('Grid Frequency (Hz)')
    plt.tight_layout()
    plt.savefig(os.path.join(STATIC_OUT, 'fig3_freq_load_scatter.png'), dpi=150)
    plt.close()

    # 4. Animation 1: Time-Window Progression of Grid Frequency
    df_anim = df.iloc[:200].copy()
    df_anim['window_batch'] = (np.arange(len(df_anim)) // 20) + 1
    df_anim['sample_idx'] = np.arange(len(df_anim)) % 20
    fig_anim1 = px.line(
        df_anim, x='sample_idx', y='frequency_hz', animation_frame='window_batch',
        range_y=[df_anim['frequency_hz'].min() * 0.9995, df_anim['frequency_hz'].max() * 1.0005],
        title='Animation 1: Grid Frequency Progression Across Sequential Windows',
        labels={'sample_idx': 'Sample Index in Window', 'frequency_hz': 'Frequency (Hz)', 'window_batch': 'Window'}
    )
    fig_anim1.write_html(os.path.join(ANIM_OUT, 'anim1_freq_windows.html'), include_plotlyjs='cdn')

    # 5. Animation 2: Load vs Frequency Across Operating Hours
    df_anim['hour'] = df_anim['timestamp'].dt.hour
    fig_anim2 = px.scatter(
        df_anim, x='load_mw', y='frequency_hz', color='period_group', animation_frame='hour',
        range_x=[df_anim['load_mw'].min() * 0.95, df_anim['load_mw'].max() * 1.05],
        range_y=[df_anim['frequency_hz'].min() * 0.9995, df_anim['frequency_hz'].max() * 1.0005],
        title='Animation 2: Frequency vs. Load Dynamics by Hour of Day',
        labels={'load_mw': 'System Load (MW)', 'frequency_hz': 'Frequency (Hz)', 'hour': 'Hour'}
    )
    fig_anim2.write_html(os.path.join(ANIM_OUT, 'anim2_hourly_scatter.html'), include_plotlyjs='cdn')


def run_full_pipeline(filepath=RAW_DATA_PATH):
    """Execute all stages and save summary JSON for the Flask dashboard."""
    ensure_dirs()
    raw_df = load_data(filepath)
    std_df, std_info = standardize_data(raw_df)
    filt_df, filt_info = filter_data(std_df)
    clean_df, clean_info = clean_data(filt_df)
    stats = compute_statistics(clean_df)
    generate_visualizations(clean_df)

    summary = {
        'topic_id': 'GRD-03',
        'title': 'Grid Frequency Volatility Analysis',
        'standardization': std_info,
        'filtering': filt_info,
        'cleaning': clean_info,
        'statistics': stats,
        'preview': clean_df.head(10).astype(str).to_dict(orient='records')
    }
    with open(os.path.join(TABLE_OUT, 'results_summary.json'), 'w') as f:
        json.dump(summary, f, indent=2)
    return summary
