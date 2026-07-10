# Invoice Reconciliation Evaluation Framework

This evaluation framework provides comprehensive assessment of the LangGraph-based invoice reconciliation pipeline using **Ragas** and **LangSmith** integration.

## 🚀 Quick Start

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   ```bash
   # Copy and edit environment configuration
   cp evaluation/.env.template .env
   # Edit .env with your LangSmith API key and database credentials
   ```

   **LangSmith Setup (for trace publishing):**
   - Sign up at [https://smith.langchain.com/](https://smith.langchain.com/)
   - Get your API key from Settings → API Keys
   - Set `LANGSMITH_API_KEY=your_api_key_here` in your `.env` file
   - Optionally customize `LANGSMITH_PROJECT` name

3. **Test LangSmith Integration (Optional)**
   ```bash
   python evaluation/test_langsmith_integration.py
   ```

4. **Generate Test Data**
   ```bash
   python evaluation/data/generate_test_data.py
   ```

5. **Run Evaluation**
   ```bash
   python evaluation/run_evaluation.py
   ```

   **View Results:**
   - Local HTML report: `evaluation/reports/[evaluation_id]_report.html`
   - LangSmith dashboard: Check the link in console output or your LangSmith project

## 📊 Features

### Evaluation Metrics

**Ragas Metrics:**
- **Faithfulness**: LLM analysis adherence to retrieved business rules
- **Answer Relevancy**: Analysis relevance to detected discrepancies  
- **Context Precision**: Business rule retrieval accuracy
- **Context Recall**: Completeness of rule retrieval

**Custom Domain Metrics:**
- **Financial Accuracy**: Precision of amount calculations and status detection
- **Discrepancy Detection**: Precision/recall for identifying invoice issues
- **Analysis Quality**: LLM output structure and content evaluation
- **Overall Pipeline Score**: Weighted composite score

### LangSmith Integration

- **Distributed Tracing**: Complete pipeline execution tracking
- **Node-level Monitoring**: Individual LangGraph node performance
- **LLM Call Tracking**: Model inference monitoring
- **Retrieval Quality**: ChromaDB/RAG operation analysis

### Test Data

**Synthetic Test Cases (30 cases total):**
- **Perfect Match**: No discrepancies (5 cases)
- **Missing Tracking**: Missing tracking numbers (5 cases)
- **Duplicate Entries**: Duplicate tracking entries (5 cases)
- **Amount Mismatch**: Financial calculation discrepancies (5 cases)  
- **Failed Invoices**: Rejected/failed invoice processing (5 cases)
- **Complex Scenarios**: Multiple simultaneous issues (5 cases)

## 📁 Directory Structure

```
evaluation/
├── __init__.py
├── README.md
├── config.py                 # Configuration settings
├── tracing.py               # LangSmith tracing utilities
├── run_evaluation.py        # Main evaluation script
├── .env.template           # Environment configuration template
├── data/
│   ├── __init__.py
│   ├── synthetic_generator.py    # Test data generation
│   ├── generate_test_data.py     # Data generation script
│   └── test_cases/              # Generated test data
│       ├── ground_truth.json
│       ├── system_data.json
│       └── vendor_invoice_*.xlsx
├── metrics/
│   ├── __init__.py
│   ├── ragas_evaluator.py       # Ragas metrics implementation
│   └── custom_metrics.py        # Domain-specific metrics
├── runners/
│   ├── __init__.py
│   └── batch_evaluator.py       # Batch evaluation runner
└── reports/
    ├── __init__.py
    ├── report_generator.py      # HTML report generation
    └── [generated reports]
```

## 🛠 Usage Examples

### Basic Evaluation
```bash
# Run evaluation on all test cases
python evaluation/run_evaluation.py

# Run evaluation on limited cases
python evaluation/run_evaluation.py --max-cases 5

# Skip Ragas evaluation (faster)
python evaluation/run_evaluation.py --disable-ragas

# Disable LangSmith tracing
python evaluation/run_evaluation.py --disable-tracing
```

### Custom Financial Tolerance
```bash
# Set 5% tolerance for financial accuracy
python evaluation/run_evaluation.py --tolerance 0.05
```

### Report Generation Only
```bash
# Generate report for specific evaluation
python evaluation/run_evaluation.py --report-only batch_eval_20261201_143022

# Skip report generation during evaluation
python evaluation/run_evaluation.py --skip-report
```

### Programmatic Usage

```python
from evaluation.runners.batch_evaluator import BatchEvaluator
from evaluation.reports.report_generator import EvaluationReportGenerator

# Initialize evaluator
evaluator = BatchEvaluator(
    enable_ragas=True,
    enable_custom_metrics=True,
    enable_tracing=True,
    financial_tolerance=0.01
)

# Run evaluation
report = evaluator.run_batch_evaluation("evaluation/data/test_cases")

# Generate HTML report
generator = EvaluationReportGenerator()
generator.generate_html_report(report, "my_report.html")
```

## 📈 Metrics Interpretation

### Success Criteria (from plan)
- **Financial Accuracy**: >95% precision in amount calculations
- **Discrepancy Detection**: >90% recall for identifying issues  
- **LLM Analysis Quality**: >85% JSON structure compliance
- **RAG Retrieval**: >80% context relevance score
- **End-to-End Pipeline**: <2 second average evaluation time per invoice

### Performance Ratings
- **Excellent**: 80%+ score
- **Good**: 60-79% score  
- **Needs Improvement**: <60% score

## 🔧 Configuration

### Environment Variables
```env
# LangSmith Configuration
LANGSMITH_API_KEY=your_api_key_here
LANGSMITH_PROJECT=invoice-reconciliation-eval
LANGSMITH_TRACING=true

# Database Configuration
SUPABASE_DB_HOST=your_host
SUPABASE_DB_NAME=your_db
SUPABASE_DB_USER=your_user
SUPABASE_DB_PASSWORD=your_password
SUPABASE_DB_PORT=5432

# Model Configuration  
LLM_MODEL=llama3.2
LLM_BASE_URL=http://localhost:11434
```

### Evaluation Settings
```python
# In evaluation/config.py
BATCH_SIZE = 10
FINANCIAL_TOLERANCE = 0.01
TEST_DATA_PATH = "evaluation/data"
REPORTS_PATH = "evaluation/reports"
```

## 📊 Report Outputs

### Generated Files
- `{evaluation_id}_report.json`: Raw evaluation data
- `{evaluation_id}_report.html`: Comprehensive HTML report with visualizations
- `{evaluation_id}_summary.csv`: CSV summary for analysis
- `plots/`: Performance visualization images

### HTML Report Sections
1. **Executive Summary**: Key metrics overview
2. **Detailed Metrics Analysis**: Performance breakdown
3. **Test Case Results**: Individual case outcomes
4. **Performance Visualizations**: Charts and graphs
5. **Recommendations**: Actionable improvement suggestions

## 🚨 Troubleshooting

### Common Issues

**1. LangSmith Connection Failed**
```bash
# Check API key configuration
echo $LANGSMITH_API_KEY
# Verify network connectivity
curl -H "Authorization: Bearer $LANGSMITH_API_KEY" https://api.smith.langchain.com/
```

**2. Database Connection Issues**
```bash
# Test database connectivity
python -c "import psycopg2; print('DB connection OK')"
```

**3. Missing Dependencies**
```bash
# Install missing packages
pip install ragas langsmith datasets openpyxl matplotlib seaborn
```

**4. Test Data Not Found**
```bash
# Regenerate test data
python evaluation/data/generate_test_data.py
```

### Performance Optimization

**For Faster Evaluation:**
- Use `--disable-ragas` flag
- Reduce `--max-cases`
- Set `--disable-tracing`

**For Memory Issues:**
- Process in smaller batches
- Disable detailed logging
- Use lighter LLM model

## 🔄 Integration with CI/CD

```yaml
# Example GitHub Actions workflow
name: Invoice Reconciliation Evaluation
on: [push, pull_request]
jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Setup Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.10'
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run evaluation
        run: python evaluation/run_evaluation.py --max-cases 5 --disable-tracing
        env:
          SUPABASE_DB_HOST: ${{ secrets.DB_HOST }}
          SUPABASE_DB_PASSWORD: ${{ secrets.DB_PASSWORD }}
```

## 📚 References

- [Ragas Documentation](https://docs.ragas.io/)
- [LangSmith Documentation](https://docs.smith.langchain.com/)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)

## 🤝 Contributing

1. Fork the repository
2. Create feature branch
3. Add evaluation metrics or improve test coverage
4. Submit pull request

## 📄 License

This evaluation framework is part of the Invoice Reconciliation Agent project.