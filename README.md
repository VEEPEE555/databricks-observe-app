# Databricks Observability Dashboard

A comprehensive Streamlit application for monitoring and observing Databricks workspace metrics, with a focus on cost tracking, performance monitoring, and resource utilization.

## Features

### Current Features (Phase 1)
- Workspace connection validation
- Basic cluster and job run monitoring
- Real-time status dashboard

### Planned Features

#### Phase 2: Cost Tracking (Priority)
- DBU consumption by cluster and job
- Cost trends and forecasting
- Interactive vs automated workload costs
- Idle time cost analysis
- Cost per GB processed

#### Phase 3: Performance & Resources
- Job execution duration tracking
- Stage and task-level metrics
- Cluster CPU/memory utilization
- Autoscaling event tracking
- Driver vs executor resource analysis

#### Phase 4+: Advanced Features
- Reliability metrics (success/failure rates, retry patterns)
- Delta Lake operations monitoring
- User activity tracking
- Performance optimization insights
- Data quality metrics
- Security and compliance tracking
- ML operations monitoring
- Streaming job monitoring
- Actionable recommendations

## Prerequisites

- Python 3.8 or higher
- Access to a Databricks workspace
- Databricks Personal Access Token (PAT)
- SQL Warehouse with Unity Catalog enabled
- Required Databricks permissions (see below)

## Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/VEEPEE555/databricks-observe-app.git
   cd databricks-observe-app
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

## Configuration

1. **Copy the environment template:**
   ```bash
   cp .env.template .env
   ```

2. **Edit `.env` file with your credentials:**
   ```bash
   # Databricks workspace URL
   DATABRICKS_HOST=https://<your-workspace>.cloud.databricks.com

   # Personal Access Token
   DATABRICKS_TOKEN=dapi...

   # SQL Warehouse ID (find in SQL > Warehouses > Connection Details)
   SQL_WAREHOUSE_ID=your-warehouse-id
   ```

### How to Get Your Credentials

#### 1. Databricks Host
- Your workspace URL (e.g., `https://dbc-12345678-9abc.cloud.databricks.com`)

#### 2. Personal Access Token (PAT)
1. Go to your Databricks workspace
2. Click on your user profile (top right)
3. Select "User Settings"
4. Go to "Access tokens" tab
5. Click "Generate new token"
6. Give it a name (e.g., "Observability Dashboard")
7. Set expiration (or leave blank for no expiration)
8. Copy the token immediately (you won't see it again!)

#### 3. SQL Warehouse ID
1. Go to "SQL" in the left sidebar
2. Click on "SQL Warehouses"
3. Select an existing warehouse or create a new one
4. Click on "Connection details"
5. Copy the "Server hostname" or "Warehouse ID"

## Required Databricks Permissions

### Workspace Permissions
- **SQL Warehouse:** `CAN_USE` permission on at least one SQL Warehouse
- **Clusters:** `CAN_VIEW` permission on clusters
- **Jobs:** `CAN_VIEW` permission on jobs

### Unity Catalog Permissions
The following `SELECT` permissions are required on system tables:

```sql
-- Billing and cost data
GRANT SELECT ON system.billing.usage TO <your-user>;
GRANT SELECT ON system.billing.list_prices TO <your-user>;

-- Compute metrics
GRANT SELECT ON system.compute.clusters TO <your-user>;
GRANT SELECT ON system.compute.node_timeline TO <your-user>;
GRANT SELECT ON system.compute.warehouses TO <your-user>;

-- Job and workflow data
GRANT SELECT ON system.lakeflow.jobs TO <your-user>;
GRANT SELECT ON system.lakeflow.job_run_timeline TO <your-user>;

-- Audit and access logs
GRANT SELECT ON system.access.audit TO <your-user>;
GRANT SELECT ON system.access.table_lineage TO <your-user>;

-- Query history
GRANT SELECT ON system.query.history TO <your-user>;
```

**Note:** You may need to ask your Databricks workspace admin to grant these permissions.

## Usage

1. **Start the Streamlit app:**
   ```bash
   streamlit run app.py
   ```

2. **Open your browser:**
   - The app should automatically open at `http://localhost:8501`
   - If not, navigate to the URL shown in the terminal

3. **Navigate the dashboard:**
   - **Main Dashboard:** Overview of workspace metrics
   - **Sidebar:** Connection status and navigation
   - **Detailed Pages:** (Coming in Phase 2+) Navigate via sidebar links

## Architecture

```
databricks-observe-app/
├── config/              # Configuration management
├── clients/             # Databricks API clients
│   ├── databricks_client.py  # REST API wrapper
│   └── sql_client.py         # System tables queries
├── services/            # Business logic (Phase 2+)
├── utils/               # Helper utilities
│   ├── data_processor.py     # Data transformations
│   ├── cache_manager.py      # Cache management
│   └── formatters.py         # Display formatting
├── pages/               # Streamlit pages (Phase 2+)
├── app.py               # Main dashboard
└── requirements.txt     # Python dependencies
```

## Data Sources

The app uses two primary data sources:

1. **System Tables** (via SQL Statement Execution API)
   - Billing and usage data
   - Cluster and job metrics
   - Audit logs
   - Query history

2. **REST APIs** (via Databricks SDK)
   - Real-time cluster status
   - Current job runs
   - Warehouse information

## Development Roadmap

### Phase 1: Foundation ✅ (Complete)
- [x] Project setup and configuration
- [x] Databricks client wrappers
- [x] Basic dashboard skeleton
- [x] Connection validation

### Phase 2: Cost Tracking (Next)
- [ ] Implement cost service
- [ ] Create detailed cost analysis page
- [ ] DBU consumption tracking
- [ ] Cost trends and forecasting

### Phase 3: Performance & Resources
- [ ] Performance monitoring service
- [ ] Resource utilization service
- [ ] Detailed performance pages

### Phase 4+: Advanced Features
- [ ] Reliability metrics
- [ ] Delta Lake monitoring
- [ ] User activity tracking
- [ ] Recommendations engine

## Troubleshooting

### Connection Issues

**Error: "Failed to create Databricks WorkspaceClient"**
- Check that `DATABRICKS_HOST` starts with `https://`
- Verify your `DATABRICKS_TOKEN` is correct
- Ensure the token hasn't expired

**Error: "Query execution failed"**
- Verify `SQL_WAREHOUSE_ID` is correct
- Check that the warehouse is running (start it in the UI)
- Ensure you have `CAN_USE` permission on the warehouse

### Permission Issues

**Error: "Permission denied" when querying system tables**
- Ask your workspace admin to grant SELECT permissions on system tables
- See "Required Databricks Permissions" section above

### Cache Issues

**Data not updating:**
- Click the "🔄 Refresh" button in the dashboard
- Data is cached for 5-10 minutes by default
- Modify `CACHE_TTL_SECONDS` in `.env` to adjust cache duration

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## License

This project is provided as-is for observability and monitoring purposes.

## Support

For issues and questions:
- Create an issue in the GitHub repository
- Check the troubleshooting section above
- Review Databricks documentation for system tables

## Acknowledgments

- Built with [Streamlit](https://streamlit.io/)
- Uses [Databricks SDK for Python](https://github.com/databricks/databricks-sdk-py)
- Visualizations with [Plotly](https://plotly.com/) and [Altair](https://altair-viz.github.io/)
