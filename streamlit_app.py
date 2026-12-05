import streamlit as st
import pandas as pd
import requests
from math import ceil

# API address
API_URL = "http://127.0.0.1:5001"

# Configure dashboard
st.set_page_config(
    page_title="AI Billing Dashboard",
    layout="wide"
)
st.title("AI Billing Dashboard")
st.write("AI token usage and cost monitoring")

# Function to retrieve JSON from Flask
def fetch_data(endpoint, params = None):
    response = requests.get(
        f"{API_URL}{endpoint}",
        params=params,
        timeout=10
    )
    response.raise_for_status()
    return response.json()

# Create pages
if "transactions_page" not in st.session_state:
    st.session_state["transactions_page"] = 1

page = st.session_state["transactions_page"]
page_size = 20

# Reset function when switching between companies
def reset_transactions_page():
    st.session_state["transactions_page"] = 1

# Retrieve information 
try:

    companies = fetch_data("/api/spending/companies")
    filters = fetch_data("/api/filters")

    # Company dropdown
    selected_company = st.selectbox(
    "Filter transactions by company",
    options=[None] + filters["companies"],
    format_func=lambda company: "All companies" if company is None else company,
    on_change=reset_transactions_page
    )

    # Platform dropdown
    selected_platform = st.selectbox(
    "Filter transactions by platform",
    options=[None] + filters["platforms"],
    format_func=lambda platform: "All platforms" if platform is None else platform,
    on_change=reset_transactions_page
    )

    filter_params = {}
    if selected_company is not None:
        filter_params["company"] = selected_company
    
    if selected_platform is not None:
        filter_params["platform"] = selected_platform
    
    filtered_options = fetch_data (
        "/api/filters", params = filter_params
    )

    selected_user = st.selectbox(
        "Filter transactions by user",
        options = [None] + filtered_options["users"],
        format_func=lambda user: "All users" if user is None else user,
        on_change=reset_transactions_page
    )

    selected_model = st.selectbox(
        "Filter transactions by model",
        options = [None] + filtered_options["models"],
        format_func=lambda model: "All models" if model is None else model,
        on_change=reset_transactions_page
    )

    transaction_params = {"page": page, "limit": page_size}

    if selected_company is not None:
        transaction_params["company"] = selected_company

    if selected_platform is not None:
        transaction_params["platform"] = selected_platform

    if selected_user is not None:
        transaction_params["unique_id"] = selected_user

    if selected_model is not None:
        transaction_params["model"] = selected_model

    transactions = fetch_data(
        "/api/transactions",
        params=transaction_params
    )
        
    users = fetch_data("/api/spending/users")
    budgets = fetch_data("/api/budgets/companies")

except (requests.RequestException, ValueError) as error:
    st.error(f"Unable to retrieve API data: {error}")
    st.stop()

# Convert JSON responses into pandas DataFrames
transactions_df = pd.DataFrame(transactions)
companies_df = pd.DataFrame(companies)
users_df = pd.DataFrame(users)
budgets_df = pd.DataFrame(budgets)


# Calculate dashboard summary metrics
if not companies_df.empty:
    total_spending = pd.to_numeric(
        companies_df["total_spent"]
    ).sum()

    total_transactions = companies_df[
        "transaction_count"
    ].sum()

else:
    total_spending = 0
    total_transactions = 0

# Display summary metrics
col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Total AI Spending",
        f"${total_spending:,.2f}"
    )

with col2:
    st.metric(
        "Total Transactions",
        f"{total_transactions:,}"
    )


# Display transactions table
st.subheader("Transactions")
st.dataframe(transactions_df)

# 
matching_transactions = total_transactions

if selected_company is not None:
    matching_transactions = sum(
        row["transaction_count"]
        for row in companies
        if row["company"] == selected_company
    )

# Establish total pages based on number of company specific transactions 
total_pages = max(1, ceil(matching_transactions / page_size))


# Switching pages functionality
def change_page (step):
    st.session_state["transactions_page"] += step

previous_col, status_col, next_col = st.columns(3)

previous_col.button(
    "Previous",
    disabled = (page <=1),
    on_click = change_page,
    args=(-1,)
)

status_col.caption(f"Page {page} of {total_pages}")

next_col.button(
    "Next",
    disabled=(page >= total_pages),
    on_click=change_page,
    args=(1,)
)

# Company spending visualization
st.subheader("Company Spending")

if not companies_df.empty:

    # Convert spending values into numeric data
    companies_df["total_spent"] = pd.to_numeric(
        companies_df["total_spent"]
    )

    # Display company spending bar chart
    st.bar_chart(
        companies_df,
        x="company",
        y="total_spent"
        )

else:
    st.info("No company spending data available.")


# User spending visualization
st.subheader("Top 10 Users by Spending")

if not users_df.empty:

    # Convert spending values into numeric data
    users_df["total_spent"] = pd.to_numeric(
        users_df["total_spent"]
    )

    # Select the 10 highest-spending users
    top_users = users_df.nlargest(10, "total_spent")

    # Display user spending bar chart
    st.bar_chart(
        top_users,
        x="unique_id",
        y="total_spent"
    )

else:
    st.info("No user spending data available.")



# Company budget tracking
st.subheader("Company Budget Tracking")

if not budgets_df.empty:

    # Loop through each company's budget data
    for _, row in budgets_df.iterrows():

        company = row["company"]
        budget = float(row["budget_amount"])
        spent = float(row["total_spent"])
        remaining = float(row["remaining_budget"])

        # Calculate percentage of budget used
        percentage = (
            (spent / budget) * 100
            if budget > 0 else None
        )

        st.write(f"**{company}**")

        # Display budget utilization progress bar
        if percentage is not None:
            st.progress(
                min(max(percentage / 100, 0.0), 1.0),
                text=f"{percentage:.2f}% of budget used"
            )
        else:
            st.info("No budget allocated.")

        # Display budget metrics
        col1, col2, col3 = st.columns(3)

        col1.metric("Allocated Budget", f"${budget:,.2f}")
        col2.metric("Total Spent", f"${spent:,.8f}")
        col3.metric("Remaining", f"${remaining:,.8f}")

        # Warn when a company exceeds its budget
        if remaining < 0:
            st.warning(f"{company} has exceeded its budget.")

        st.divider()

else:
    st.info("No company budget data available.")
