from datetime import datetime


def reserve_time(reserve_start_time):
    if not reserve_start_time:
        return ""

    now = datetime.now()
    time_diff = (reserve_start_time - now).total_seconds()


    # 1. 即将开始（1分钟内）
    if 0 < time_diff < 60*5:
        return "即将开始"

    # 2. 几分钟后开始（1小时内）
    elif 60*5 <= time_diff < 60*60:
        mins = int(time_diff // 60)
        return f"{mins}分钟后开始"

    # 3. 几小时后开始（1天内）
    elif 60*60 <= time_diff < 60*60*24:
        hours = int(time_diff // (60*60))
        return f"{hours}小时后开始"

    # 4. 几天后开始（3天内）
    elif 60*60*24 <= time_diff < 60*60*24*3:
        days = int(time_diff // (60*60*24))
        return f"{days}天后开始"

    else:
        return ''