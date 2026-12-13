# Starts the PostgreSQL server installed on drive D (needed after every PC restart).
$pg = "D:\PostgreSQL\pgsql\bin\pg_ctl.exe"
& $pg -D "D:\PostgreSQL\data" status *> $null
if ($LASTEXITCODE -eq 0) { Write-Host "PostgreSQL is already running."; exit 0 }
& $pg -D "D:\PostgreSQL\data" -l "D:\PostgreSQL\postgres.log" -o "-p 5432 -c listen_addresses=localhost" start -w
