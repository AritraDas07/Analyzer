import os
import sqlite3
import pandas as pd
import numpy as np
from flask import Flask, render_template, request, jsonify, flash, redirect, url_for
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'super_secret_key_student_analyzer'
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Ensure folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('models', exist_ok=True)

DATABASE = 'database.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with app.app_context():
        db = get_db()
        db.executescript('''
            CREATE TABLE IF NOT EXISTS datasets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                upload_date TIMESTAMP NOT NULL,
                row_count INTEGER NOT NULL,
                columns_json TEXT NOT NULL,
                file_path TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_id INTEGER NOT NULL,
                school TEXT, sex TEXT, age INTEGER, address TEXT,
                famsize TEXT, pstatus TEXT, medu INTEGER, fedu INTEGER,
                mjob TEXT, fjob TEXT, reason TEXT, guardian TEXT,
                traveltime INTEGER, studytime INTEGER, failures INTEGER,
                schoolsup TEXT, famsup TEXT, paid TEXT, activities TEXT,
                nursery TEXT, higher TEXT, internet TEXT, romantic TEXT,
                famrel INTEGER, freetime INTEGER, goout INTEGER,
                dalc INTEGER, walc INTEGER, health INTEGER, absences INTEGER,
                g1 INTEGER, g2 INTEGER, g3 INTEGER,
                risk_score REAL, prediction TEXT, recommendation TEXT,
                FOREIGN KEY(dataset_id) REFERENCES datasets(id)
            );

            CREATE TABLE IF NOT EXISTS trained_models (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_id INTEGER NOT NULL,
                model_name TEXT NOT NULL,
                model_type TEXT NOT NULL,
                accuracy REAL, precision_score REAL, recall REAL,
                f1_score REAL, auc_score REAL,
                model_path TEXT NOT NULL,
                features_json TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL,
                FOREIGN KEY(dataset_id) REFERENCES datasets(id)
            );
        ''')
        db.commit()

# --- ROUTES ---
@app.route('/')
def index():
    db = get_db()
    
    datasets = db.execute('SELECT * FROM datasets ORDER BY upload_date DESC LIMIT 5').fetchall()
    total_datasets = db.execute('SELECT COUNT(*) FROM datasets').fetchone()[0]
    total_students = db.execute('SELECT COUNT(*) FROM students').fetchone()[0]
    total_models = db.execute('SELECT COUNT(*) FROM trained_models').fetchone()[0]
    
    # Calculate some averages if students exist
    avg_grade = 0
    if total_students > 0:
        avg_grade = db.execute('SELECT AVG(g3) FROM students').fetchone()[0] or 0
        
    return render_template('dashboard.html', 
                           datasets=datasets, 
                           stats={
                               'total_datasets': total_datasets,
                               'total_students': total_students,
                               'total_models': total_models,
                               'avg_grade': round(avg_grade, 1)
                           })

@app.route('/upload', methods=['GET'])
def upload():
    return render_template('upload.html')

import json
from werkzeug.utils import secure_filename
from utils.data_processor import process_csv

@app.route('/api/upload', methods=['POST'])
def api_upload():
    if 'file' not in request.files:
        flash('No file part', 'error')
        return redirect(url_for('upload'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No selected file', 'error')
        return redirect(url_for('upload'))
        
    imputation = request.form.get('imputation', 'drop')
        
    if file and file.filename.endswith('.csv'):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        try:
            df, stats = process_csv(filepath, imputation_strategy=imputation)
            
            db = get_db()
            cursor = db.cursor()
            
            # Insert dataset record
            cursor.execute('''
                INSERT INTO datasets (filename, upload_date, row_count, columns_json, file_path)
                VALUES (?, ?, ?, ?, ?)
            ''', (filename, datetime.now(), stats['row_count'], json.dumps(stats['columns']), filepath))
            dataset_id = cursor.lastrowid
            
            # Insert students
            records = df.to_dict('records')
            for record in records:
                cols = list(record.keys())
                vals = list(record.values())
                # Add dataset_id
                cols.append('dataset_id')
                vals.append(dataset_id)
                
                placeholders = ', '.join(['?'] * len(vals))
                col_names = ', '.join(cols)
                
                cursor.execute(f'INSERT INTO students ({col_names}) VALUES ({placeholders})', vals)
                
            db.commit()
            
            flash(f'Dataset processed successfully: {stats["row_count"]} students loaded.', 'success')
            return redirect(url_for('eda'))
            
        except Exception as e:
            flash(f'Error processing file: {str(e)}', 'error')
            return redirect(url_for('upload'))
            
    flash('Invalid file type. Please upload a CSV.', 'error')
    return redirect(url_for('upload'))

@app.route('/eda')
def eda():
    dataset_id = request.args.get('dataset_id')
    db = get_db()
    
    if not dataset_id:
        latest = db.execute('SELECT id FROM datasets ORDER BY upload_date DESC LIMIT 1').fetchone()
        if latest:
            dataset_id = latest[0]
            
    datasets = db.execute('SELECT id, filename FROM datasets ORDER BY upload_date DESC').fetchall()
    
    return render_template('eda.html', dataset_id=dataset_id, datasets=datasets)

@app.route('/api/eda/<int:dataset_id>/data')
def api_eda_data(dataset_id):
    db = get_db()
    students = db.execute('SELECT * FROM students WHERE dataset_id = ?', (dataset_id,)).fetchall()
    
    if not students:
        return jsonify({'error': 'Dataset not found or empty'}), 404
        
    df = pd.DataFrame([dict(s) for s in students])
    
    # Grade Distribution
    grade_counts = df['g3'].value_counts().sort_index()
    
    # Study Time vs Grade
    study_time_avg = df.groupby('studytime')['g3'].mean().round(2).to_dict()
    
    # Absences impact
    df['absence_bins'] = pd.cut(df['absences'], bins=[-1, 2, 5, 10, 100], labels=['0-2', '3-5', '6-10', '>10'])
    absences_avg = df.groupby('absence_bins')['g3'].mean().round(2).to_dict()
    
    # Gender Performance
    gender_avg = df.groupby('sex')['g3'].mean().round(2).to_dict()
    
    # Top Correlations with G3 (Numeric only)
    numeric_df = df.select_dtypes(include=[np.number]).drop(columns=['id', 'dataset_id', 'prediction', 'risk_score'], errors='ignore')
    correlations = numeric_df.corr()['g3'].drop('g3', errors='ignore').sort_values(key=abs, ascending=False).head(5).round(3).to_dict()
    
    return jsonify({
        'grade_distribution': {
            'labels': [str(k) for k in grade_counts.keys()],
            'data': grade_counts.tolist()
        },
        'study_time': {
            'labels': [str(k) for k in study_time_avg.keys()],
            'data': list(study_time_avg.values())
        },
        'absences': {
            'labels': list(absences_avg.keys()),
            'data': list(absences_avg.values())
        },
        'gender': {
            'labels': list(gender_avg.keys()),
            'data': list(gender_avg.values())
        },
        'correlations': {
            'labels': list(correlations.keys()),
            'data': list(correlations.values())
        }
    })

import uuid
import threading
from utils.model_trainer import train_model

# Global dictionary to store job statuses
TRAINING_JOBS = {}

@app.route('/train')
def train():
    db = get_db()
    datasets = db.execute('SELECT * FROM datasets ORDER BY upload_date DESC').fetchall()
    return render_template('train.html', datasets=datasets)

@app.route('/api/train', methods=['POST'])
def api_train():
    data = request.json
    dataset_id = data.get('dataset_id')
    model_type = data.get('model_type', 'Random Forest')
    task_type = data.get('task_type', 'binary')
    test_size = float(data.get('test_size', 20)) / 100.0
    features = data.get('features', [])
    
    if not dataset_id:
        return jsonify({'error': 'Dataset ID required'}), 400
        
    job_id = str(uuid.uuid4())
    TRAINING_JOBS[job_id] = {'status': 'processing', 'progress': 10, 'message': 'Loading dataset...'}
    
    def train_task(job_id, dataset_id, model_type, task_type, test_size, features):
        try:
            # Simulate steps for UI
            import time
            time.sleep(0.5)
            TRAINING_JOBS[job_id] = {'status': 'processing', 'progress': 40, 'message': 'Preprocessing data...'}
            
            with app.app_context():
                db = get_db()
                students = db.execute('SELECT * FROM students WHERE dataset_id = ?', (dataset_id,)).fetchall()
                df = pd.DataFrame([dict(s) for s in students])
                
                time.sleep(0.5)
                TRAINING_JOBS[job_id] = {'status': 'processing', 'progress': 70, 'message': 'Training model...'}
                
                model_path, metrics, importance_json, cm_json = train_model(
                    df, dataset_id, model_type, task_type, test_size, features
                )
                
                TRAINING_JOBS[job_id] = {'status': 'processing', 'progress': 90, 'message': 'Evaluating...'}
                time.sleep(0.5)
                
                # Save to DB
                cursor = db.cursor()
                cursor.execute('''
                    INSERT INTO trained_models 
                    (dataset_id, model_name, model_type, accuracy, precision_score, recall, f1_score, auc_score, model_path, features_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    dataset_id, f"{model_type} ({task_type})", model_type,
                    metrics.get('accuracy'), metrics.get('precision'), metrics.get('recall'), 
                    metrics.get('f1'), metrics.get('auc'), model_path, importance_json, datetime.now()
                ))
                model_id = cursor.lastrowid
                db.commit()
                
                TRAINING_JOBS[job_id] = {'status': 'completed', 'progress': 100, 'model_id': model_id}
                
        except Exception as e:
            TRAINING_JOBS[job_id] = {'status': 'error', 'message': str(e)}
            
    # Start thread
    thread = threading.Thread(target=train_task, args=(job_id, dataset_id, model_type, task_type, test_size, features))
    thread.daemon = True
    thread.start()
    
    return jsonify({'job_id': job_id})

@app.route('/api/train/status/<job_id>')
def api_train_status(job_id):
    job = TRAINING_JOBS.get(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    return jsonify(job)

@app.route('/api/train/results/<int:model_id>')
def api_train_results(model_id):
    db = get_db()
    model = db.execute('SELECT * FROM trained_models WHERE id = ?', (model_id,)).fetchone()
    if not model:
        return jsonify({'error': 'Model not found'}), 404
        
    model_dict = dict(model)
    # Get confusion matrix from file if possible, or we should have saved it to DB.
    # I'll just load the joblib model to get cm
    try:
        import joblib
        model_data = joblib.load(model['model_path'])
        model_dict['cm'] = model_data.get('cm', [])
    except:
        model_dict['cm'] = []
        
    return jsonify(model_dict)

@app.route('/results')
def results():
    model_id = request.args.get('model_id')
    db = get_db()
    
    if not model_id:
        latest = db.execute('SELECT id FROM trained_models ORDER BY created_at DESC LIMIT 1').fetchone()
        if latest:
            model_id = latest[0]
            
    return render_template('results.html', model_id=model_id)

from utils.predictor import predict_and_score

@app.route('/predictions')
def predictions():
    dataset_id = request.args.get('dataset_id')
    db = get_db()
    
    if not dataset_id:
        latest = db.execute('SELECT id FROM datasets ORDER BY upload_date DESC LIMIT 1').fetchone()
        if latest:
            dataset_id = latest[0]
            
    datasets = db.execute('SELECT id, filename FROM datasets ORDER BY upload_date DESC').fetchall()
    return render_template('predictions.html', dataset_id=dataset_id, datasets=datasets)

@app.route('/api/predictions/<int:dataset_id>')
def api_predictions(dataset_id):
    db = get_db()
    # Find the latest model for this dataset
    model = db.execute('SELECT model_path FROM trained_models WHERE dataset_id = ? ORDER BY created_at DESC LIMIT 1', (dataset_id,)).fetchone()
    
    if not model:
        return jsonify({'error': 'No trained model found for this dataset. Please train a model first.'}), 404
        
    students = db.execute('SELECT * FROM students WHERE dataset_id = ?', (dataset_id,)).fetchall()
    if not students:
        return jsonify({'error': 'No students found.'}), 404
        
    df = pd.DataFrame([dict(s) for s in students])
    
    try:
        results_df = predict_and_score(df, model['model_path'])
        
        # Save results back to DB for persistence if needed (optional, doing it here to allow profile view)
        cursor = db.cursor()
        for idx, row in results_df.iterrows():
            cursor.execute('''
                UPDATE students 
                SET prediction = ?, risk_score = ?, recommendation = ? 
                WHERE id = ?
            ''', (str(row['prediction']), float(row['risk_score']), str(row['recommendation']), int(row['id'])))
        db.commit()
        
        # Select required columns for the table
        out_df = results_df[['id', 'school', 'sex', 'age', 'g1', 'g2', 'prediction', 'risk_score', 'risk_badge', 'recommendation']]
        return jsonify(out_df.to_dict('records'))
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/student/<int:student_id>')
def student_detail(student_id):
    db = get_db()
    student = db.execute('SELECT * FROM students WHERE id = ?', (student_id,)).fetchone()
    if not student:
        flash('Student not found.', 'error')
        return redirect(url_for('predictions'))
        
    # Get class averages for the dataset
    dataset_id = student['dataset_id']
    avgs = db.execute('''
        SELECT AVG(studytime) as study, AVG(absences) as abs, AVG(failures) as fail, 
               AVG(famsup='yes') as fam, AVG(health) as hlth, AVG(activities='yes') as act,
               AVG(g1) as g1, AVG(g2) as g2, AVG(g3) as g3
        FROM students WHERE dataset_id = ?
    ''', (dataset_id,)).fetchone()
    
    return render_template('student_detail.html', student=dict(student), avgs=dict(avgs))

from flask import send_file
from utils.report_generator import generate_pdf_report, generate_excel_report

@app.route('/reports')
def reports():
    db = get_db()
    datasets = db.execute('SELECT * FROM datasets ORDER BY upload_date DESC').fetchall()
    return render_template('reports.html', datasets=datasets)

@app.route('/api/reports/pdf', methods=['POST'])
def api_reports_pdf():
    dataset_id = request.form.get('dataset_id')
    if not dataset_id:
        flash('Please select a dataset', 'error')
        return redirect(url_for('reports'))
        
    db = get_db()
    dataset = db.execute('SELECT * FROM datasets WHERE id = ?', (dataset_id,)).fetchone()
    students = db.execute('SELECT * FROM students WHERE dataset_id = ?', (dataset_id,)).fetchall()
    
    if not students:
        flash('No data found for this dataset', 'error')
        return redirect(url_for('reports'))
        
    df = pd.DataFrame([dict(s) for s in students])
    
    # If no predictions exist, we should ideally handle it, but we assume predictions run via the UI earlier
    # or we can check if risk_badge exists. The DB schema doesn't have risk_badge, so we re-compute or 
    # expect it to be present from /api/predictions. Let's assume prediction was saved.
    
    stats = {
        'total': len(df),
        'at_risk': len(df[df['risk_score'] >= 70]) if 'risk_score' in df.columns else 0
    }
    
    # We need risk_badge to generate report correctly
    if 'risk_score' in df.columns:
        df['risk_badge'] = df['risk_score'].apply(lambda x: 'Critical' if x >= 70 else ('Warning' if x >= 40 else 'On Track'))
    else:
        df['risk_badge'] = 'Unknown'
        
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], f'report_{dataset_id}.pdf')
    generate_pdf_report(df, filepath, dataset['filename'], stats)
    
    return send_file(filepath, as_attachment=True, download_name=f'EduAnalytics_Report_{dataset["filename"]}.pdf')

@app.route('/api/reports/excel', methods=['POST'])
def api_reports_excel():
    dataset_id = request.form.get('dataset_id')
    if not dataset_id:
        flash('Please select a dataset', 'error')
        return redirect(url_for('reports'))
        
    db = get_db()
    dataset = db.execute('SELECT * FROM datasets WHERE id = ?', (dataset_id,)).fetchone()
    students = db.execute('SELECT * FROM students WHERE dataset_id = ?', (dataset_id,)).fetchall()
    
    if not students:
        flash('No data found for this dataset', 'error')
        return redirect(url_for('reports'))
        
    df = pd.DataFrame([dict(s) for s in students])
    
    if 'risk_score' in df.columns:
        df['risk_badge'] = df['risk_score'].apply(lambda x: 'Critical' if pd.notnull(x) and x >= 70 else ('Warning' if pd.notnull(x) and x >= 40 else 'On Track'))
        
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], f'export_{dataset_id}.xlsx')
    generate_excel_report(df, filepath)
    
    return send_file(filepath, as_attachment=True, download_name=f'EduAnalytics_Export_{dataset["filename"]}.xlsx')

@app.route('/api/datasets')
def api_datasets():
    # List all datasets
    db = get_db()
    datasets = db.execute('SELECT * FROM datasets ORDER BY upload_date DESC').fetchall()
    return jsonify([dict(d) for d in datasets])

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
