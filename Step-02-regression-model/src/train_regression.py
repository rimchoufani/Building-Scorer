import numpy as np
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.multioutput import MultiOutputRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


def rmse(y_true, y_pred):
    return np.sqrt(mean_squared_error(y_true, y_pred))


# 1) Load data
df = pd.read_csv("data/green_architecture_dataset (1).csv")

# 2) Targets (Step 1)
y = df[["energy_consumption_sqft", "carbon_emission_tons"]]

# 3) Features (ONLY realistic inputs)
X = df.drop(columns=[
    # identifiers / not available
    "building_id",
    "surrounding_green_space",
    "energy_efficiency_score",
    "green_certification",
    "Environment Design",

    # targets / labels
    "energy_consumption_sqft",
    "carbon_emission_tons"
])

# 4) Split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# 5) Preprocess
cat_cols = X.select_dtypes(include=["object", "string"]).columns.tolist()
num_cols = X.select_dtypes(exclude=["object", "string"]).columns.tolist()

numeric_pipe = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median"))
])

categorical_pipe = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="constant", fill_value="Unknown")),
    ("onehot", OneHotEncoder(handle_unknown="ignore"))
])

preprocess = ColumnTransformer(
    transformers=[
        ("num", numeric_pipe, num_cols),
        ("cat", categorical_pipe, cat_cols),
    ]
)

# 6) Model (baseline)
regressor = MultiOutputRegressor(
    RandomForestRegressor(
        n_estimators=300,
        random_state=42,
        n_jobs=-1
    )
)

model = Pipeline(steps=[
    ("preprocess", preprocess),
    ("regressor", regressor)
])

# 7) Train
model.fit(X_train, y_train)

# 8) Evaluate
pred = model.predict(X_test)

energy_true = y_test["energy_consumption_sqft"].values
carbon_true = y_test["carbon_emission_tons"].values
energy_pred = pred[:, 0]
carbon_pred = pred[:, 1]

print("\n=== Step 1 Regression Results (UPDATED FEATURE SET) ===")
print(f"Features used: {X.shape[1]}")
print(f"Energy MAE : {mean_absolute_error(energy_true, energy_pred):.4f}")
print(f"Energy RMSE: {rmse(energy_true, energy_pred):.4f}")
print(f"Carbon MAE : {mean_absolute_error(carbon_true, carbon_pred):.4f}")
print(f"Carbon RMSE: {rmse(carbon_true, carbon_pred):.4f}")

# 9) Save model
joblib.dump(model, "models/step1_energy_carbon_regressor.joblib")
print("\nSaved to: models/step1_energy_carbon_regressor.joblib")