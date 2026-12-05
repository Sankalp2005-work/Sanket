# SANKET — Database Backup & Restore Guide (Phase 19)

## Export Demo Database State
For local PostgreSQL (`127.0.0.1:5433`, user `sanket`, database `sanket_db`), use PostgreSQL custom archive format (`-Fc`) so table constraints and indexes restore cleanly:

```powershell
$env:PGPASSWORD = "sanket_dev_password"
& "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" `
  -h 127.0.0.1 -p 5433 -U sanket -d sanket_db `
  -Fc -f .\sanket_demo_backup.dump
```

*(If running via `docker compose up -d`, use `docker exec sanket_postgres pg_dump -U sanket -d sanket_db -Fc > sanket_demo_backup.dump`.)*

## Restore Database State
Restore into a clean recreated database so `pgvector` and all foreign key constraints are preserved:

```powershell
$env:PGPASSWORD = "sanket_dev_password"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" `
  -h 127.0.0.1 -p 5433 -U sanket -d postgres `
  -c "DROP DATABASE IF EXISTS sanket_db WITH (FORCE); CREATE DATABASE sanket_db OWNER sanket;"
& "C:\Program Files\PostgreSQL\16\bin\pg_restore.exe" `
  -h 127.0.0.1 -p 5433 -U sanket -d sanket_db --no-owner .\sanket_demo_backup.dump
```

## Fast Re-Seed Alternative
If a mid-demo reset is needed and no custom manual edits need preserving:
```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.seed_demo
```

## Verification Record
- Tested on 2026-12-05 against `127.0.0.1:5433/sanket_db` after `seed_demo.py`:
  - `pg_dump -Fc` produced `129,727` bytes.
  - Clean `DROP/CREATE DATABASE` + `pg_restore --no-owner` restored cleanly with exit code `0`, all 9 FK constraints on `grievances` preserved, and all `50` backend pytest cases passing afterwards.
