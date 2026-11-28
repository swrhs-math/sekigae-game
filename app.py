import streamlit as st
from collections import Counter
import threading

# --- 初期設定 ---
DEFAULT_MAX_NUMBER = 40   # 数字の上限
DEFAULT_MAX_ROUNDS = 5    # 規定のゲーム数
ADMIN_PASSWORD = "1112"  # 司会者用パスワード

# --- 全員で共有するゲームデータ ---
class GameState:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset(DEFAULT_MAX_ROUNDS, DEFAULT_MAX_NUMBER, DEFAULT_MAX_NUMBER)

    def reset(self, max_rounds, max_number, target_players):
        self.round = 1
        self.max_rounds = max_rounds
        self.max_number = max_number
        self.target_players = target_players
        self.confirmed = {}           # {名前: 確定した数字}
        self.current_submissions = {} # {名前: 今ラウンドで選んだ数字}
        self.last_round_log = []      # 直前ラウンドの結果表示用
        self.is_finished = False

    def get_available_numbers(self):
        used = set(self.confirmed.values())
        return [n for n in range(1, self.max_number + 1) if n not in used]

    def process_round(self):
        """現在の入力者だけで集計・確定し、次のラウンドへ進める"""
        counts = Counter(self.current_submissions.values())
        logs = []

        for name, num in self.current_submissions.items():
            if counts[num] == 1:
                self.confirmed[name] = num
                logs.append(f"✅ **{name}** さん：**{num}** で確定！")
            else:
                logs.append(f"❌ **{name}** さん：{num}（{counts[num]}人とかぶり）")

        self.last_round_log = logs
        self.current_submissions.clear()

        if len(self.confirmed) >= self.target_players or self.round >= self.max_rounds:
            self.is_finished = True
        else:
            self.round += 1

@st.cache_resource
def get_game_state():
    return GameState()

state = get_game_state()

# --- 画面の基本設定 ---
st.set_page_config(page_title="席替えサドンデス", layout="centered")
st.title("🎯 席替えサドンデス")

if st.button("🔄 画面を最新状態に更新"):
    st.rerun()

# --- 現在のステータス表示 ---
col1, col2, col3 = st.columns(3)
col1.metric("現在のラウンド", f"{state.round} / {state.max_rounds}")
col2.metric("確定した人数", f"{len(state.confirmed)} / {state.target_players} 人")
col3.metric("今ラウンドの入力済み", f"{len(state.current_submissions)} 人")

st.divider()

# --- ゲーム終了時の表示 ---
if state.is_finished:
    st.success("🎉 ゲーム終了！最終結果は以下の通りです。")
    if state.confirmed:
        sorted_results = sorted(state.confirmed.items(), key=lambda x: x[1])
        st.table([{"数字": num, "確定した人": name} for name, num in sorted_results])
    else:
        st.info("確定した人はいませんでした。")

# --- ゲーム進行中の入力フォーム（参加者用） ---
else:
    available_numbers = state.get_available_numbers()

    st.subheader(f"第 {state.round} ラウンド：数字を選択")
    st.caption(f"残りの選べる数字：{len(available_numbers)} 個")

    with st.form("submit_form", clear_on_submit=True):
        raw_name = st.text_input("あなたの名前（または出席番号）を入力してください")
        selected_num = st.selectbox("数字を選んでください（確定済みは除外されます）", available_numbers)
        submitted = st.form_submit_button("この数字で送信する")

        if submitted:
            name = raw_name.strip()
            with state.lock:
                if not name:
                    st.error("名前を入力してください。")
                elif name in state.confirmed:
                    st.warning(f"「{name}」さんはすでに数字（{state.confirmed[name]}）が確定しているため送信できません。")
                elif name in state.current_submissions:
                    st.warning(f"「{name}」さんは今ラウンドですでに送信済みです。結果発表をお待ちください。")
                elif selected_num not in state.get_available_numbers():
                    st.error("その数字はすでに確定しています。画面を更新してください。")
                else:
                    state.current_submissions[name] = selected_num
                    st.success(f"「{name}」さんの入力を受け付けました！（選んだ数字は集計まで秘密です）")

# --- 直前ラウンドの結果表示 ---
if state.last_round_log:
    st.divider()
    st.subheader("📢 直前ラウンドの結果")
    for msg in state.last_round_log:
        st.write(msg)

# --- 確定済み一覧（折りたたみ） ---
if state.confirmed and not state.is_finished:
    with st.expander(f"確定済みの数字一覧を見る（{len(state.confirmed)}人）"):
        sorted_results = sorted(state.confirmed.items(), key=lambda x: x[1])
        st.table([{"数字": num, "名前": name} for name, num in sorted_results])

# --- サイドバー：司会者（管理者）用メニュー ---
with st.sidebar:
    st.header("🔧 司会者用メニュー")
    pwd = st.text_input("管理者パスワード", type="password")

    if pwd == ADMIN_PASSWORD:
        st.success("認証済み")

        # 現在の入力状況の確認
        remaining_expected = max(0, state.target_players - len(state.confirmed))
        st.write(f"**今ラウンドの入力済み：{len(state.current_submissions)} / {remaining_expected} 人**")
        if state.current_submissions:
            st.caption("入力済み（数字は非表示）：" + "、".join(state.current_submissions.keys()))
        else:
            st.caption("まだ誰も入力していません。")

        # 人数に満たなくても集計して次へ進むボタン
        if st.button(
            "⚖️ 現在の入力者で集計して次へ",
            type="primary",
            disabled=state.is_finished or len(state.current_submissions) == 0,
            use_container_width=True
        ):
            with state.lock:
                state.process_round()
            st.rerun()

        # 途中でゲームを終了して結果発表するボタン
        if st.button(
            "🏁 ゲームを終了して最終結果を表示",
            disabled=state.is_finished,
            use_container_width=True
        ):
            with state.lock:
                if state.current_submissions:
                    state.process_round()
                state.is_finished = True
            st.rerun()

        st.divider()
        st.subheader("ゲーム設定・リセット")
        new_max_number = st.number_input("数字の上限", min_value=2, max_value=100, value=state.max_number)
        new_target_players = st.number_input("参加人数（自動終了の目安）", min_value=2, max_value=100, value=state.target_players)
        new_max_rounds = st.number_input("規定ゲーム数", min_value=1, max_value=20, value=state.max_rounds)

        if st.button("🗑️ 設定を反映してリセット", use_container_width=True):
            with state.lock:
                state.reset(new_max_rounds, new_max_number, new_target_players)
            st.rerun()