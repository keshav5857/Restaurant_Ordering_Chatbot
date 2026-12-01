# Restaurant Ordering Bot

## Run on Windows PowerShell

1. Extract the ZIP.
2. Open PowerShell in the extracted project folder.
3. Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

4. Start the chatbot:

```powershell
python -m streamlit run app.py
```

5. Optional: enter an OpenAI API key in the sidebar to use the LLM. Without a key, the app uses a basic offline demo parser. The assignment's LLM requirement is demonstrated when a valid API key is supplied.

## Example prompts

- Show me the menu
- I want 2 pizzas and 1 burger
- Show my bill
- Confirm my order

## Logic

Menu and prices are stored in `menu.csv`. The system prompt supplies the menu to the LLM. The LLM extracts item names and quantities into JSON. Python validates the items and calculates the bill using menu prices. The LLM does not calculate the bill.
