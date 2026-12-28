-- ============================================================================
-- 高中高频词汇 500 · Supabase 专用表与 RLS 安全加固 SQL（可选升级）
--
-- 说明：
--   网页默认已零配置复用项目里现有的 public.planner_states 表（独立随机 UUID，
--   并通过 __app = "hs_vocab_500_v1" 与「小树苗英语启蒙手账」完全隔离）。
--
--   如果你希望彻底堵死匿名 GET ?select=* 扫描整表的风险，并为高中词库使用独立表：
--   1. 打开 Supabase Dashboard -> SQL Editor。
--   2. 粘贴并运行本脚本全部内容。
--   3. 回到网页「④ 云同步 & AI 设置」-> 把后端模式切换为「专用加固 RPC 模式」并测试连接。
--   4. 如需把旧表里的进度迁到新表，先点一次「立即同步」确认本地是最新，再切模式后点「开启云同步」或用原同步码导入恢复。
-- ============================================================================

-- 1. 创建高中高频词汇专用状态表
create table if not exists public.hs_vocab_states (
  state_key uuid primary key,
  data jsonb not null,
  updated_at timestamptz not null default now(),
  device_label text
);

-- 2. 开启 RLS 并彻底撤销 anon / authenticated 对表的直接访问权限
alter table public.hs_vocab_states enable row level security;
revoke all on table public.hs_vocab_states from anon, authenticated;

-- 3. 精确按 state_key 读取单行（不允许全表扫描或枚举同步码）
create or replace function public.get_hs_vocab_state(p_state_key uuid)
returns table (
  state_key uuid,
  data jsonb,
  updated_at timestamptz
)
language sql
security definer
set search_path = ''
as $$
  select s.state_key, s.data, s.updated_at
  from public.hs_vocab_states s
  where s.state_key = p_state_key
  limit 1;
$$;

-- 4. 精确按 state_key 写入或更新单行（拒绝空值或非本应用数据包）
create or replace function public.upsert_hs_vocab_state(
  p_state_key uuid,
  p_data jsonb,
  p_updated_at timestamptz,
  p_device_label text default null
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_state_key is null or p_data is null then
    return false;
  end if;

  if coalesce(p_data->>'__app', '') <> 'hs_vocab_500_v1' then
    return false;
  end if;

  insert into public.hs_vocab_states (state_key, data, updated_at, device_label)
  values (
    p_state_key,
    p_data,
    coalesce(p_updated_at, now()),
    p_device_label
  )
  on conflict (state_key) do update
  set
    data = excluded.data,
    updated_at = excluded.updated_at,
    device_label = coalesce(excluded.device_label, public.hs_vocab_states.device_label);

  return true;
end;
$$;

-- 5. 收紧默认 PUBLIC 权限，仅允许 anon 与 authenticated 调用上述两个 RPC
revoke all on function public.get_hs_vocab_state(uuid) from public;
revoke all on function public.upsert_hs_vocab_state(uuid, jsonb, timestamptz, text) from public;
grant execute on function public.get_hs_vocab_state(uuid) to anon, authenticated;
grant execute on function public.upsert_hs_vocab_state(uuid, jsonb, timestamptz, text) to anon, authenticated;
