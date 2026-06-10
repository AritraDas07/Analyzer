import os
import time
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
from sklearn.preprocessing import StandardScaler, LabelEncoder

def train_model(df, dataset_id, model_type, task_type, test_size=0.2, features=None):
    """
    Trains a model and returns metrics and model path.
    task_type: 'binary' (Pass/Fail) or 'ordinal' (A/B/C/D/F)
    """
    # Define target
    if task_type == 'binary':
        # Pass if G3 >= 10, else Fail
        y = (df['g3'] >= 10).astype(int)
    else:
        # Ordinal: A:16-20, B:14-15, C:12-13, D:10-11, F:<10
        conditions = [
            (df['g3'] >= 16),
            (df['g3'] >= 14) & (df['g3'] < 16),
            (df['g3'] >= 12) & (df['g3'] < 14),
            (df['g3'] >= 10) & (df['g3'] < 12),
            (df['g3'] < 10)
        ]
        choices = [4, 3, 2, 1, 0] # mapped to integers for training
        y = np.select(conditions, choices, default=0)

    # Define features
    if features and len(features) > 0:
        X_raw = df[features].copy()
    else:
        X_raw = df.drop(columns=['g3', 'g1', 'g2', 'prediction', 'risk_score', 'recommendation'], errors='ignore')

    # One-hot encoding for categorical variables
    X = pd.get_dummies(X_raw, drop_first=True)
    feature_names = X.columns.tolist()

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)

    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Select model
    if model_type == 'Random Forest':
        clf = RandomForestClassifier(n_estimators=100, random_state=42)
    elif model_type == 'Logistic Regression':
        clf = LogisticRegression(max_iter=1000, random_state=42)
    elif model_type == 'Decision Tree':
        clf = DecisionTreeClassifier(random_state=42)
    elif model_type == 'SVM':
        clf = SVC(probability=True, random_state=42)
    else:
        raise ValueError("Invalid model type")

    # Train
    clf.fit(X_train_scaled, y_train)

    # Predict
    y_pred = clf.predict(X_test_scaled)
    if hasattr(clf, "predict_proba"):
        y_prob = clf.predict_proba(X_test_scaled)
    else:
        y_prob = None

    # Calculate metrics
    metrics = {
        'accuracy': accuracy_score(y_test, y_pred),
    }

    if task_type == 'binary':
        metrics['precision'] = precision_score(y_test, y_pred, zero_division=0)
        metrics['recall'] = recall_score(y_test, y_pred, zero_division=0)
        metrics['f1'] = f1_score(y_test, y_pred, zero_division=0)
        if y_prob is not None:
            metrics['auc'] = roc_auc_score(y_test, y_prob[:, 1])
        else:
            metrics['auc'] = 0.0
    else:
        metrics['precision'] = precision_score(y_test, y_pred, average='weighted', zero_division=0)
        metrics['recall'] = recall_score(y_test, y_pred, average='weighted', zero_division=0)
        metrics['f1'] = f1_score(y_test, y_pred, average='weighted', zero_division=0)
        metrics['auc'] = 0.0 # Multi-class AUC needs more complex handling

    # Feature Importance (if applicable)
    feature_importance = {}
    if hasattr(clf, 'feature_importances_'):
        importances = clf.feature_importances_
        indices = np.argsort(importances)[::-1]
        for f in range(min(10, len(feature_names))):
            feature_importance[feature_names[indices[f]]] = float(importances[indices[f]])
    elif hasattr(clf, 'coef_'):
        importances = np.abs(clf.coef_[0])
        indices = np.argsort(importances)[::-1]
        for f in range(min(10, len(feature_names))):
            feature_importance[feature_names[indices[f]]] = float(importances[indices[f]])

    # Confusion Matrix
    cm = confusion_matrix(y_test, y_pred).tolist()

    # Save model
    timestamp = int(time.time())
    model_filename = f"model_{dataset_id}_{timestamp}.pkl"
    model_path = os.path.join('models', model_filename)
    
    model_data = {
        'model': clf,
        'scaler': scaler,
        'features': feature_names,
        'task_type': task_type,
        'importance': feature_importance,
        'cm': cm
    }
    joblib.dump(model_data, model_path)

    return model_path, metrics, json.dumps(feature_importance), json.dumps(cm)
