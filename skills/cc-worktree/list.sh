#!/usr/bin/env bash
# 列出当前仓库除主 worktree 外的所有 worktree，每行 TSV：
#   path  branch  dirty(未提交文件数)  unpushed(未推送提交数，无remote为-)  unmerged(未合并到主干的提交数)  active(最近活跃)  current(1=会话所在)  commits(领先主干的提交，最多 3 条)  files(未提交文件，最多 5 个)
# 主干 = 主 worktree 当前分支（若其远程追踪分支领先本地，则取远程追踪分支；detached 时回退 origin/HEAD）。
# 排序：有未提交改动优先 > 有未推送/未合并提交 > 其余，同级按最近活跃倒序。最近活跃 = max(最后提交时间, 未提交文件的 mtime)
set -euo pipefail

cur=$(git rev-parse --show-toplevel)
now=$(date +%s)
wts=$(git worktree list --porcelain | sed -n 's/^worktree //p')
main_wt=$(head -1 <<<"$wts")
has_remote=$(git -C "$main_wt" remote)

base=$(git -C "$main_wt" branch --show-current 2>/dev/null || true)
if [ -z "$base" ]; then
  base=$(git -C "$main_wt" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null || true)
fi
if [ -z "$base" ]; then
  for cand in origin/main origin/master main master; do
    if git -C "$main_wt" rev-parse --verify --quiet "$cand" >/dev/null 2>&1; then
      base="$cand"
      break
    fi
  done
fi
if [ -z "$base" ]; then
  base=$(git -C "$main_wt" rev-parse --verify --quiet HEAD 2>/dev/null || true)
fi
if [ -n "$base" ] && git -C "$main_wt" show-ref --verify --quiet "refs/heads/$base" 2>/dev/null; then
  base_up=$(git -C "$main_wt" rev-parse --verify --abbrev-ref --quiet "${base}@{upstream}" 2>/dev/null) || base_up=""
  if [ -z "$base_up" ] && git -C "$main_wt" rev-parse --verify --quiet "refs/remotes/origin/$base" >/dev/null 2>&1; then
    base_up="origin/$base"
  fi
  if [ -n "$base_up" ] && git -C "$main_wt" merge-base --is-ancestor "$base" "$base_up" 2>/dev/null; then
    base="$base_up"
  fi
fi

ago() {
  local s=$((now - $1))
  if   ((s < 3600));  then echo "$((s / 60))分钟前"
  elif ((s < 86400)); then echo "$((s / 3600))小时前"
  else                     echo "$((s / 86400))天前"
  fi
}

while IFS= read -r wt; do
  git -C "$wt" rev-parse --is-inside-work-tree >/dev/null 2>&1 || continue # 已删除 / bare
  has_head=0
  git -C "$wt" rev-parse --verify --quiet HEAD >/dev/null 2>&1 && has_head=1

  branch_raw=$(git -C "$wt" branch --show-current 2>/dev/null || true)
  if [ -n "$branch_raw" ]; then
    branch="$branch_raw"
  elif ((has_head)); then
    branch="(detached $(git -C "$wt" rev-parse --short HEAD))"
  else
    branch="(unborn)"
  fi

  files=$({
    if ((has_head)); then
      git -C "$wt" diff --name-only HEAD
    else
      git -C "$wt" diff --cached --name-only
    fi
    git -C "$wt" ls-files --others --exclude-standard
  } | sort -u)
  dirty=$(grep -c . <<<"$files" || true)

  if ((has_head)); then
    active=$(git -C "$wt" log -1 --format=%ct)
  else
    active=0
  fi
  while IFS= read -r f; do
    [ -e "$wt/$f" ] || continue
    m=$(stat -f %m "$wt/$f") # macOS stat 语法，Linux 上改 stat -c %Y
    ((m > active)) && active=$m
  done <<<"$files"

  if ((has_head)) && [ -n "$base" ]; then
    unmerged=$(git -C "$wt" rev-list --count "$base..HEAD")
    commits=$(git -C "$wt" log -n 3 --format=%s "$base..HEAD" | paste -sd'|' -)
  else
    unmerged="-"
    commits=""
  fi

  if ((has_head)) && [ -n "$has_remote" ]; then
    up_ref=""
    if [ -n "$branch_raw" ]; then
      up_name=$(git -C "$wt" rev-parse --verify --abbrev-ref --quiet "@{upstream}" 2>/dev/null) || up_name=""
      if [ -n "$up_name" ] && [ "${up_name#*/}" = "$branch_raw" ]; then
        up_ref="$up_name"
      elif git -C "$wt" rev-parse --verify --quiet "refs/remotes/origin/$branch_raw" >/dev/null 2>&1; then
        up_ref="refs/remotes/origin/$branch_raw"
      elif [ -n "$up_name" ]; then
        up_ref="$up_name"
      fi
    fi
    if [ -n "$up_ref" ]; then
      unpushed=$(git -C "$wt" rev-list --count "$up_ref..HEAD")
    else
      unpushed=$(git -C "$wt" rev-list --count HEAD --not --remotes)
    fi
  else
    unpushed="-"
  fi

  if ((dirty > 0)); then
    prio=2
  elif [[ "$unpushed" =~ ^[1-9] ]] || [[ "$unmerged" =~ ^[1-9] ]]; then
    prio=1
  else
    prio=0
  fi

  printf '%d\t%d\t%s\t%s\t%d\t%s\t%s\t%s\t%d\t%s\t%s\n' \
    "$prio" "$active" "$wt" "$branch" "$dirty" "$unpushed" "$unmerged" "$(ago "$active")" \
    "$([ "$wt" = "$cur" ] && echo 1 || echo 0)" "$commits" "$(head -5 <<<"$files" | paste -sd, -)"
done < <(tail -n +2 <<<"$wts") | sort -t$'\t' -k1,1nr -k2,2nr | cut -f3-
