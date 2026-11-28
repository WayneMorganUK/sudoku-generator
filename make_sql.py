# make_sql.py
import json

def convert_json_to_sql(input_filename="puzzles_database.json", output_filename="seed_puzzles.sql", append=False):
    """append=False rebuilds the table (DROP + CREATE). append=True keeps existing rows and only adds new ones."""

    print(f"📦 Reading puzzle assets from {input_filename}...")
    try:
        with open(input_filename, "r") as f:
            puzzles = json.load(f)
    except FileNotFoundError:
        print(f"❌ Error: Could not find {input_filename}. Please run pipeline.py first!")
        return

    print(f"🛠️ Compiling database schema and formatting SQL queries...")
    
    sql_statements = []
    
    # 1. Add Drop/Create Table schema directives (Perfect for Cloudflare D1 migrations)
    if not append:
        sql_statements.append("DROP TABLE IF EXISTS puzzles;")
    sql_statements.append("""
CREATE TABLE IF NOT EXISTS puzzles (
    id TEXT PRIMARY KEY,
    difficulty TEXT,
    clues INTEGER,
    puzzle TEXT,
    solution TEXT,
    solution_steps TEXT
);
""")
    
    # 2. Convert each puzzle into an optimized SQLite INSERT statement
    for item in puzzles:
        # Cloudflare D1 handles text columns cleanly. We escape single quotes for SQL safety.
        p_id = item["id"].replace("'", "''")
        diff = item["difficulty"].replace("'", "''")
        clues = item["clues"]
        puzzle_str = item["puzzle"].replace("'", "''")
        sol_str = item["solution"].replace("'", "''")
        
        # Serialize the array of human steps into a valid JSON string text block
        steps_json = json.dumps(item["solution_steps"]).replace("'", "''")
        
        insert = "INSERT OR IGNORE INTO" if append else "INSERT INTO"
        stmt = f"{insert} puzzles (id, difficulty, clues, puzzle, solution, solution_steps) VALUES ('{p_id}', '{diff}', {clues}, '{puzzle_str}', '{sol_str}', '{steps_json}');"
        sql_statements.append(stmt)
        
    # 3. Write out the executable .sql seeding script
    with open(output_filename, "w", encoding="utf-8") as f:
        f.write("\n".join(sql_statements))
        
    print(f"✅ Success! Compiled SQL seed engine instructions written to: {output_filename}")

if __name__ == "__main__":
    import argparse, sys
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Convert a puzzle JSON file to a SQL seed script.")
    parser.add_argument("input", nargs="?", default="puzzles_database.json")
    parser.add_argument("output", nargs="?", default="seed_puzzles.sql")
    parser.add_argument("--append", action="store_true", help="add to the existing table instead of rebuilding it")
    args = parser.parse_args()
    convert_json_to_sql(args.input, args.output, append=args.append)
