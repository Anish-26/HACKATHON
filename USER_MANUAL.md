# 🟢 Beginner's Guide: AI Data Analyst Dashboard

Welcome! Even if you have **never** written a line of code or used SQL before, this dashboard is built exactly for you. This guide will walk you through how to use the dashboard step-by-step.

---

## 🎯 What is this Dashboard?
Think of this dashboard like ChatGPT, but specifically for your spreadsheets and data. 

Instead of staring at a massive Excel file with thousands of rows, you just ask a simple question in English, like *"What are my top 5 videos?"* 
The dashboard instantly reads your data, creates the perfect chart, and gives you 3 written takeaways.

---

## 🚀 Getting Started

When you open the dashboard at `http://localhost:3000`, you will see:
1. A **Search Box** where you type questions
2. **Suggested Queries** (buttons on the left)
3. A **Target Indicator** (top right) showing what dataset you are looking at

By default, the dashboard is loaded with a dataset called `youtube_content_creation_clean`. This contains data about almost 4,500 YouTube videos!

---

## 🗣️ How to Ask Questions

### Option A: Use the Suggestion Buttons (Easiest)
If you don't know what to ask, just click one of the light blue buttons on the left side of the screen. 
- Try clicking **"Top 5 categories by total views"**.
- The dashboard will spin for a second, and boom! A chart appears.

### Option B: Type Your Own Question
Click the search bar that says *"Ask anything..."* and type normal English.
Here are some fun things to try with the YouTube dataset:
- *"Show me the average likes by language"*
- *"Which region has the longest videos?"*
- *"Show the distribution of sentiment scores"*
- *"What is the total number of comments for US videos?"*

Press **Enter** or click the blue paper airplane button to send it.

---

## 📊 Reading Your Results

When the dashboard finishes thinking, it gives you three things:

1. **The Chart (Top):** A visual graph of your answer. If it's a trend over time, it will be a line chart. If it's a comparison, it will be a bar chart. *Tip: Hover your mouse over the bars/lines to see the exact numbers!*
2. **Key Insights (Bottom Left):** The AI reads the chart for you and writes exactly 3 bullet points summarizing the most important facts.
3. **Generated SQL (Bottom Right):** This is the "computer language" the AI used to talk to the database. You don't need to understand this, but it's there if you want to learn how databases work behind the scenes!

---

## 📁 How to Upload Your Own Data

The coolest feature is that you can bring your **own** data! Do you have a spreadsheet of your business sales, employee records, or personal budget? Let's analyze it!

1. Make sure your data is saved as a **.CSV file**. (In Excel or Google Sheets, go to *File > Download > Comma Separated Values (.csv)*).
2. Click the **"Upload CSV"** button in the top right corner of the dashboard.
3. Select your `.csv` file from your computer.
4. Wait for the "Upload Successful" alert.
5. **Look at the Target Indicator** — it should now show the name of your file!

**That's it!** You can now type questions about *your* data into the search bar. The AI will automatically read your column names and figure out the math.

> **Note on Privacy:** Your CSV file is saved securely on your own computer inside a local database. The actual data rows are **never** sent to Google — only the column names (like "Price" or "Date") are sent so the AI knows what math to do.

---

## ❓ Troubleshooting

* **The dashboard is spinning forever / returning an error:** Make sure the black terminal window running your python backend is still open in the background!
* **It says my query was blocked:** The AI has safety measures. You cannot ask it to "delete my data" or "erase the table". You can only ask it to `show`, `compare`, or `summarize`.
* **The chart looks weird:** Sometimes AI makes a mistake. Just rephrase your question slightly! Instead of *"sales"*, try *"total sales by month"*.

Enjoy chatting with your data! 🚀
