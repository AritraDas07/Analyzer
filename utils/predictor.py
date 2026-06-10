import joblib
import pandas as pd
import numpy as np

def predict_and_score(df, model_path):
    """
    Loads model, predicts for df, calculates risk score and recommendations.
    Returns df with new columns: prediction, risk_score, recommendation, risk_badge
    """
    model_data = joblib.load(model_path)
    clf = model_data['model']
    scaler = model_data['scaler']
    features = model_data['features']
    task_type = model_data['task_type']

    # Prepare features for prediction
    X_raw = df.copy()
    X = pd.get_dummies(X_raw, drop_first=True)
    
    # Ensure all required columns exist in the prediction set
    for f in features:
        if f not in X.columns:
            X[f] = 0
            
    # Keep only the features the model was trained on, in the same order
    X = X[features]
    X_scaled = scaler.transform(X)

    predictions = clf.predict(X_scaled)
    if hasattr(clf, "predict_proba"):
        probabilities = clf.predict_proba(X_scaled)
    else:
        probabilities = None

    results = df.copy()
    
    if task_type == 'binary':
        # 1 = Pass, 0 = Fail
        results['prediction'] = ['Pass' if p == 1 else 'Fail' for p in predictions]
    else:
        # Ordinal: 4:A, 3:B, 2:C, 1:D, 0:F
        grade_map = {4: 'A (16-20)', 3: 'B (14-15)', 2: 'C (12-13)', 1: 'D (10-11)', 0: 'F (<10)'}
        results['prediction'] = [grade_map.get(p, 'Unknown') for p in predictions]

    # Calculate Risk Score (0 to 100)
    risk_scores = []
    recommendations = []
    badges = []

    for idx, row in results.iterrows():
        base_risk = 0.0
        
        # 1. Base risk from model probability
        if probabilities is not None:
            if task_type == 'binary':
                fail_prob = probabilities[idx][0] # Index 0 is fail
                base_risk += fail_prob * 60
            else:
                # Sum probabilities of D (1) and F (0)
                fail_prob = probabilities[idx][0] + probabilities[idx][1]
                base_risk += fail_prob * 60
        else:
            if task_type == 'binary' and predictions[idx] == 0:
                base_risk += 60
            elif task_type == 'ordinal' and predictions[idx] <= 1:
                base_risk += 60

        # 2. Add risk for high absences
        absences = row.get('absences', 0)
        if absences > 10:
            base_risk += 15
        elif absences > 5:
            base_risk += 5

        # 3. Add risk for previous failures
        failures = row.get('failures', 0)
        if failures > 0:
            base_risk += 15 * min(failures, 2)

        # 4. Add risk for low previous grades
        g1 = row.get('g1', 10)
        g2 = row.get('g2', 10)
        if g1 < 10: base_risk += 5
        if g2 < 10: base_risk += 5

        risk_score = min(max(base_risk, 0), 100)
        risk_scores.append(round(risk_score, 1))

        # Determine Badge
        if risk_score >= 70:
            badges.append('Critical')
        elif risk_score >= 40:
            badges.append('Warning')
        else:
            badges.append('On Track')

        # Generate personalized recommendation
        recs = []
        if absences > 5:
            recs.append("Address high absence rate immediately.")
        if row.get('studytime', 2) < 2:
            recs.append("Increase weekly study time by 5+ hours.")
        if failures > 0:
            recs.append("Extra tutoring or remedial classes recommended.")
        if row.get('goout', 3) >= 4 and risk_score > 50:
            recs.append("Discuss balancing social activities with academic focus.")
        if g1 < 10 or g2 < 10:
            recs.append("Review foundational concepts from previous terms.")
        
        if not recs:
            recs.append("Maintain current study habits.")
            
        recommendations.append(" ".join(recs[:2])) # Keep top 2 recs

    results['risk_score'] = risk_scores
    results['recommendation'] = recommendations
    results['risk_badge'] = badges

    return results
