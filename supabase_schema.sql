-- Таблица пользователей (регистрация через бота)
CREATE TABLE IF NOT EXISTS users (
  tg_user_id text PRIMARY KEY,
  username   text DEFAULT '',
  first_name text DEFAULT '',
  last_name  text DEFAULT '',
  created_at timestamptz DEFAULT now()
);

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
CREATE POLICY "anon_all_users" ON users
  FOR ALL TO anon USING (true) WITH CHECK (true);

-- Если таблицы payment_requests и user_balances ещё не созданы:
CREATE TABLE IF NOT EXISTS payment_requests (
  id             uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  tg_user_id     text,
  username       text,
  tariff         text,
  amount         text,
  screenshot_url text,
  status         text DEFAULT 'pending',
  created_at     timestamptz DEFAULT now()
);

ALTER TABLE payment_requests ENABLE ROW LEVEL SECURITY;
CREATE POLICY "anon_all_payment_requests" ON payment_requests
  FOR ALL TO anon USING (true) WITH CHECK (true);

CREATE TABLE IF NOT EXISTS user_balances (
  tg_user_id text PRIMARY KEY,
  username   text DEFAULT '',
  balance    integer DEFAULT 0
);

ALTER TABLE user_balances ENABLE ROW LEVEL SECURITY;
CREATE POLICY "anon_all_user_balances" ON user_balances
  FOR ALL TO anon USING (true) WITH CHECK (true);
