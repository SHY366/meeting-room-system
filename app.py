from flask import Flask, render_template, request, jsonify, redirect, session, g, url_for, flash
from models import User, EmailCode, Meeting_room, Reservation, Feedback
from utils.decorators import login_required, admin_required
from utils.filter import reserve_time
from utils.extensions import db, migrate, mail
from datetime import datetime, timedelta, date
from email.mime.text import MIMEText
from email.header import Header
from sqlalchemy import func
import config
import random
import string
import logging
import smtplib

app = Flask(__name__)
app.config.from_object(config)
db.init_app(app)
migrate.init_app(app, db)
mail.init_app(app)
app.add_template_filter(reserve_time, 'reserve_time')


@app.before_request
def before_request():
    user_id = session.get('user_id')
    if user_id:
        user = db.session.get(User, user_id)
        g.user = user
    else:
        g.user = None


@app.context_processor
def context_processor():
    return {
        'user': g.user  # 给所有模板注入user变量，不用在每个render_template手动传参
    }


# 展示首页，包含分页的会议室列表和最新的已处理反馈
@app.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    per_page = 3
    pagination = Meeting_room.query.order_by(Meeting_room.id).paginate(page=page, per_page=per_page, error_out=False)
    processed_feedbacks = Feedback.query.filter(Feedback.status == "PROCESSED").order_by(
        Feedback.created_at.desc()).limit(3).all()
    rooms = pagination.items
    return render_template('index.html', rooms=rooms, pagination=pagination, processed_feedbacks=processed_feedbacks)


# 处理用户登录，验证账号密码，根据角色跳转页面，维护登录状态
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template("login.html")
    else:
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember')

        user = db.session.scalar(db.select(User).where(User.username == username))

        if user and user.check_password(password):

            session['user_id'] = user.id
            session['user_role'] = user.role

            # 记住我功能：session永久有效（7天）
            if remember:
                session.permanent = True

            # 根据角色跳转到不同页面
            if user.role == 'ADMIN':
                flash('管理员登录成功！', 'success')
                return redirect("/admin")
            else:
                flash('登录成功！', 'success')
                return redirect("/")

        else:
            print("用户名或密码错误！")
            flash('用户名或密码错误！', 'error')
            return redirect("/login")


# 注册
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == "GET":
        return render_template("register.html")
    else:
        email = request.form.get("email")
        username = request.form.get("username")
        password = request.form.get("password")
        code = request.form.get("code")
        existing_user = db.session.scalar(db.select(User).where(User.username == username))
        if existing_user:
            return jsonify({"result": False, "message": "用户名已存在！"})
        code_model = db.session.scalar(db.select(EmailCode).where(EmailCode.email == email, EmailCode.code == code))
        # timedelta
        if not code_model or (datetime.now() - code_model.create_time) > timedelta(minutes=10):
            return jsonify({"result": False, "message": "请输入正确的验证码！"})
        user = User(email=email, username=username, password=password)
        db.session.add(user)
        db.session.commit()
        return jsonify({"result": True, "message": '注册成功！'})


# 处理密码重置，验证验证码、邮箱、用户名，修改密码并标记验证码已使用
@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == "GET":
        return render_template("forgot_password.html")
    else:
        email = request.form.get("email")
        username = request.form.get("username")
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")
        code = request.form.get("code")
        # 校验
        if new_password != confirm_password:
            return jsonify({"result": False, "message": "两次密码输入不一致！"})

        existing_user = db.session.scalar(db.select(User).where(User.username == username))
        if not existing_user:
            return jsonify({"result": False, "message": "该用户尚未注册！"})
        # 验证码正确且未过期（10分钟）
        code_model = db.session.scalar(
            db.select(EmailCode).where(EmailCode.email == existing_user.email, EmailCode.code == code)
        )

        if not code_model or (datetime.now() - code_model.create_time) > timedelta(minutes=10):
            return jsonify({"result": False, "message": "请输入正确的验证码！"})

        if existing_user.email != email:
            return jsonify({"result": False, "message": "该用户名对应的邮箱不正确！"})

        existing_user.password = new_password
        code_model.is_used = True
        db.session.commit()

        return jsonify({"result": True, "message": "密码重置成功！请登录。"})


# 生成4位数字验证码，通过SMTP发送到用户邮箱，同时保存验证码到数据库
@app.route('/email/code', methods=['GET', 'POST'])
def email_code():
    email = request.args.get('email')
    if not email:
        return jsonify({'result': False, 'message': 'Please enter your email!'})
    # 生成4位数字验证码
    code = ''.join(random.sample(string.digits * 4, 4))

    # 构造邮件内容
    try:
        subject = "MR System Verification Code"
        body = f"Your verification code is: {code}\nValid for 10 minutes."
        msg = MIMEText(body, 'plain', 'utf-8')
        msg['Subject'] = Header(subject, 'utf-8')
        msg['From'] = app.config['MAIL_USERNAME']
        msg['To'] = email

        # 连接QQ邮箱SMTP，发送邮件
        server = smtplib.SMTP_SSL(app.config['MAIL_SERVER'], app.config['MAIL_PORT'])
        server.login(app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        server.sendmail(app.config['MAIL_USERNAME'], [email], msg.as_string())
        server.quit()

        # 日志
        logging.info(f"Verification code {code} sent to {email}")
    except Exception as e:
        logging.error(f"Failed to send email: {str(e)}")
        logging.warning(f"Backup code: {code}")  # 邮件发送失败时的备用验证码

    # 存入数据库
    code_model = EmailCode(code=code, email=email)
    db.session.add(code_model)
    db.session.commit()

    return jsonify({
        "result": True,
        "message": f"Verification code sent! (Check spam folder if not received)"
    })


# 登出，清楚用户的登录状态，跳回首页
@app.route('/logout', methods=['GET', 'POST'])
def logout():
    session.pop('user_id', None)
    return redirect("/")


# 根据条件筛选可用的会议室，排除时间冲突和没有在开放时间内的会议室
@app.route('/reservation', methods=['GET', 'POST'])
@login_required
def reservation():
    all_rooms = Meeting_room.query.all()
    filtered_rooms = all_rooms.copy()
    date_str = request.args.get('date')
    start_time_str = request.args.get('start_time')
    end_time_str = request.args.get('end_time')
    participants = request.args.get('participants', type=int)
    location = request.args.get('location', '').strip()
    equipment = request.args.get('equipment', '').strip()
    # 筛选部分
    # 1
    if participants is not None:
        filtered_rooms = [room for room in filtered_rooms if room.capacity >= participants]
    # 2
    if equipment:
        filtered_rooms = [room for room in filtered_rooms if equipment in room.equipment]
    # 3
    if location:
        filtered_rooms = [room for room in filtered_rooms if location in room.location]
    # 4
    if date_str and start_time_str and end_time_str:
        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            target_start = datetime.strptime(start_time_str, '%H:%M').time()
            target_end = datetime.strptime(end_time_str, '%H:%M').time()
            # 找出当天所有有效预约
            reservations = Reservation.query.filter(
                func.date(Reservation.start_time) == target_date,
                Reservation.status != 'CANCELLED'
            ).all()
            # 冲突检测逻辑：排除和用户时间段重叠的会议室
            conflict_room_ids = set()
            for res in reservations:
                res_start = res.start_time.time()
                res_end = res.end_time.time()
                # 判断时间段是否重叠
                if target_start < res_end and target_end > res_start:
                    conflict_room_ids.add(res.room_id)
            # 在开放时间内
            filtered_rooms = [room for room in filtered_rooms if room.id not in conflict_room_ids]
            filtered_rooms = [
                room for room in filtered_rooms
                if (target_start >= room.opening_time) and (target_end <= room.closing_time)
            ]
        # 日期/时间格式错误，不进行筛选
        except ValueError:
            pass
    return render_template('reservation.html',
                           rooms=all_rooms,
                           filtered_rooms=filtered_rooms)


@app.route('/meeting_room/reservation', methods=['GET'])
def get_room_reservations():
    try:
        room_id = request.args.get('room_id', type=int)
        query_date = request.args.get('date')

        # 校验
        if not room_id or not query_date:
            return jsonify({
                'success': True,
                'message': '请传入会议室ID和查询日期！',
                'occupied_times': []
            }), 400
        try:
            target_date = datetime.strptime(query_date, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({
                'success': True,
                'message': '日期格式错误，请使用YYYY-MM-DD！',
                'occupied_times': []
            }), 400

        # 校验会议室是否存在
        # 管理员可能会在用户打开详情页后删除这个会议室
        room = db.session.get(Meeting_room, room_id)
        if not room:
            return jsonify({
                'success': True,
                'message': '该会议室不存在！',
                'occupied_times': []
            }), 404

        # 查询该会议室指定日期的所有预订记录
        start_of_day = datetime.combine(target_date, datetime.min.time())
        end_of_day = datetime.combine(target_date, datetime.max.time())

        reservations = Reservation.query.filter(
            Reservation.room_id == room_id,
            Reservation.start_time >= start_of_day,
            Reservation.end_time <= end_of_day,
            Reservation.status != 'CANCELLED',
            Reservation.status != 'REJECTED'
        ).order_by(Reservation.start_time).all()

        # 整理时间段数据
        occupied_times = []
        for res in reservations:
            occupied_times.append({
                'start_time': res.start_time.strftime('%H:%M'),
                'end_time': res.end_time.strftime('%H:%M'),
                'status': res.status
            })

        # 返回结果
        return jsonify({
            'success': True,
            'message': f'共查询到 {len(occupied_times)} 个已占用时间段',
            'occupied_times': occupied_times
        }), 200

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'查询失败：{str(e)}',
            'occupied_times': []
        }), 500


# 处理会议室预约提交，校验时间段冲突、人数、时间逻辑，创建预约记录
@app.route('/book_room/<int:room_id>', methods=['GET', 'POST'])
@login_required
def book_room(room_id):
    room = db.session.get(Meeting_room, room_id)
    if not room:
        return redirect(url_for('reservation'))
    # 传递筛选参数
    if request.method == 'GET':
        date = request.args.get('date', '')
        start_time = request.args.get('start_time', '')
        end_time = request.args.get('end_time', '')
        participants = request.args.get('participants', '')
        equipment = request.args.get('equipment', '')
        return render_template('book_room.html',
                               room=room,
                               pre_date=date,
                               pre_start=start_time,
                               pre_end=end_time,
                               pre_participants=participants,
                               pre_equipment=equipment)
    # 处理预约提交
    else:
        date = request.form.get('date')
        start_time_str = request.form.get('start_time')
        end_time_str = request.form.get('end_time')
        title = request.form.get('title', '')
        purpose = request.form.get('purpose', '')
        phone = request.form.get('phone', '')
        note = request.form.get('note', '')
        equipment_req = request.form.get('equipment_req', '')
        participants = request.form.get('participants', type=int, default=0)

        start_time = datetime.strptime(f"{date} {start_time_str}", '%Y-%m-%d %H:%M')
        end_time = datetime.strptime(f"{date} {end_time_str}", '%Y-%m-%d %H:%M')

        room_open_time = room.opening_time
        room_close_time = room.closing_time
        book_start_time = start_time.time()
        book_end_time = end_time.time()
        if book_start_time < room_open_time or book_end_time > room_close_time:
            return jsonify({
                "result": False,
                "message": f"预约时间必须在会议室开放时间内（{room.opening_time.strftime('%H:%M')}-{room.closing_time.strftime('%H:%M')}）😥😥！"
            })

        conflict = Reservation.query.filter(
            Reservation.room_id == room_id,
            Reservation.status.in_(['BOOKED', 'PENDING']),
            Reservation.start_time < end_time,
            Reservation.end_time > start_time
        ).first()

        if conflict:
            return jsonify({"result": False, "message": "该时间段该会议室已被预约！"})
        # 结束时间>开始时间
        if end_time <= start_time:
            return jsonify({"result": False, "message": "结束时间必须晚于开始时间！"})
        # 人数≤会议室容量
        if participants and participants > room.capacity:
            return jsonify({"result": False, "message": f"人数超过会议室容量（{room.capacity}人）"})

        # 创建预约记录
        reservation = Reservation(
            user_id=g.user.id,
            room_id=room_id,
            room_name=room.room_name,
            start_time=start_time,
            end_time=end_time,
            title=title,
            purpose=purpose,
            phone=phone,
            note=note,
            equipment_req=equipment_req,
            participants=participants,
            status='PENDING'
        )
        db.session.add(reservation)
        db.session.commit()

        return jsonify({"result": True, "message": "预约申请已提交，等待审核😘"})


@app.route('/my_reservation', methods=['GET', 'POST'])
@login_required
def my_reservation():
    now = datetime.now()
    # 查询用户预约，倒序
    reservations = Reservation.query.filter_by(user_id=g.user.id).order_by(Reservation.start_time.desc()).all()
    return render_template('my_reservation.html', reservations=reservations, datetime=datetime, now=now)


# 取消预约操作
@app.route('/cancel_reservation/<int:reservation_id>', methods=['POST'])
@login_required
def cancel_reservation(reservation_id):
    reservation = db.session.get(Reservation, reservation_id)

    if not reservation or reservation.user_id != g.user.id:
        return jsonify({"result": False, "message": "无权操作！"})

    if reservation.status == 'CANCELLED':
        return jsonify({"result": False, "message": "已取消！"})

    reservation.status = 'CANCELLED'
    db.session.commit()
    flash("取消成功！", "success")
    return redirect(url_for('my_reservation'))


# 会议室详情页
@app.route('/detail/<int:meeting_room_id>')
def detail(meeting_room_id):
    room = db.session.get(Meeting_room, meeting_room_id)
    if not room:
        return redirect("/")
    return render_template('detail.html', room=room, date=date)


# 用户反馈功能
@app.route('/feedback', methods=['GET', 'POST'])
@login_required
def feedback():
    if request.method == 'GET':
        return render_template('feedback.html')
    else:
        user_id = g.user.id
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form

        content = data.get('content')
        feedback_type = data.get('type')

        if not content or not feedback_type:
            return jsonify({"result": False, "message": "反馈类型和内容不能为空！"})

    try:
        feedback = Feedback(
            user_id=user_id,
            content=content,
            type=feedback_type
        )
        db.session.add(feedback)
        db.session.commit()

        return jsonify({"result": True, "message": "反馈已提交"})
    except Exception as e:
        db.session.rollback()  # 如果提交失败，就撤销之前的数据库操作
        print(f"反馈提交失败：{str(e)}")
        return jsonify({"result": False, "message": f"提交失败：{str(e)}"})


# ============ 管理员相关路由 ============
@app.route('/admin')
@admin_required
def admin_panel():
    return render_template('admin_base.html')


# 会议室
@app.route('/admin/meeting_rooms')
@admin_required
def manage_meeting_rooms():
    meeting_rooms = Meeting_room.query.all()
    return render_template('admin_meeting_rooms.html', meeting_rooms=meeting_rooms)


# 添加会议室
@app.route('/admin/meeting_rooms/add', methods=['GET', 'POST'])
@admin_required
def add_meeting_room():
    if request.method == 'POST':
        try:
            opening_time = datetime.strptime(request.form['opening_time'], '%H:%M').time()
            closing_time = datetime.strptime(request.form['closing_time'], '%H:%M').time()
            if opening_time >= closing_time:
                flash('❌ 关闭时间必须晚于开放时间！⏰', 'error')

                return render_template('admin_add_meeting_room.html')
                # 映射
            new_room = Meeting_room(
                room_name=request.form['room_name'],
                capacity=int(request.form['capacity']),
                location=request.form['location'],
                content=request.form['content'],
                floor=request.form['floor'],
                equipment=request.form['equipment'],
                opening_time=opening_time,
                closing_time=closing_time
            )
            db.session.add(new_room)
            db.session.commit()
            flash('会议室添加成功！', 'success')
            return redirect(url_for('manage_meeting_rooms'))
        except Exception as e:
            # 捕获其他错误（比如容量不是数字）
            flash(f'❌ 添加失败：{str(e)}', 'error')
            return render_template('admin_add_meeting_room.html')
    return render_template('admin_add_meeting_room.html')


# 编辑会议室
@app.route('/admin/meeting_rooms/<int:room_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_meeting_room(room_id):
    room = db.session.get(Meeting_room, room_id)
    if request.method == 'POST':
        # 直接更新会议室实例的字段（覆盖原有值）
        try:
            room.room_name = request.form.get('room_name', room.room_name)
            room.capacity = int(request.form.get('capacity', room.capacity))
            room.location = request.form.get('location', room.location)
            room.floor = request.form.get('floor', room.floor)
            room.content = request.form.get('content', room.content)
            room.equipment = request.form.get('equipment', room.equipment)
            opening_time_str = request.form.get('opening_time', '').strip()  # 为空则不修改原有值
            if opening_time_str:
                room.opening_time = datetime.strptime(opening_time_str, "%H:%M:%S").time()

            closing_time_str = request.form.get('closing_time', '').strip()
            if closing_time_str:
                room.closing_time = datetime.strptime(closing_time_str, "%H:%M:%S").time()
            db.session.commit()
            flash('会议室修改成功！', 'success')
            return redirect(url_for('manage_meeting_rooms'))
        except Exception as e:
            db.session.rollback()
            flash(f'修改失败：{str(e)}', 'error')
    return render_template('admin_edit_meeting_room.html', room=room)


# 删除会议室
@app.route('/admin/meeting_rooms/<int:room_id>/delete', methods=['POST'])
@admin_required
def delete_meeting_room(room_id):
    room = db.session.get(Meeting_room, room_id)
    if not room:
        return redirect(url_for('manage_meeting_rooms'))

    # 检查是否有关联的预订记录
    reservations = Reservation.query.filter_by(room_id=room_id).first()
    if reservations:
        flash('该会议室存在关联的预订记录，无法删除！', 'error')
        return redirect(url_for('manage_meeting_rooms'))
    db.session.delete(room)
    db.session.commit()
    flash('会议室删除成功！', 'success')
    return redirect(url_for('manage_meeting_rooms'))


# 所有预定记录
@app.route('/admin/reservations')
@admin_required
def admin_reservations():
    reservations = Reservation.query.all()
    return render_template('admin_reservations.html', all_reservations=reservations)


# 管理员审核预约，修改预约状态，记录审核信息
@app.route('/admin/approve/<int:id>', methods=['POST'])
@admin_required
def approve_reservation(id):
    res = db.session.get(Reservation, id)
    res.status = "BOOKED"
    res.approved_by = g.user.id  # 记录ID
    res.approved_at = datetime.now()
    db.session.commit()
    return redirect('/admin/reservations')


@app.route('/admin/reject/<int:id>', methods=['POST'])
@admin_required
def reject_reservation(id):
    res = db.session.get(Reservation, id)
    res.status = "REJECTED"
    res.approved_by = g.user.id
    res.approved_at = datetime.now()
    db.session.commit()
    return redirect('/admin/reservations')


# 反馈管理
@app.route('/admin/feedbacks')
@admin_required
def manage_feedbacks():
    feedbacks = Feedback.query.order_by(Feedback.created_at.desc()).all()  # 按时间倒序
    return render_template('admin_feedbacks.html', feedbacks=feedbacks)


# 回复反馈
@app.route('/admin/feedbacks/<int:feedback_id>/reply', methods=['GET', 'POST'])
@admin_required
def reply_to_feedback(feedback_id):
    feedback = db.session.get(Feedback, feedback_id)
    if request.method == 'POST':
        feedback.admin_reply = request.form['admin_reply']
        feedback.status = 'PROCESSED'
        feedback.processed_at = datetime.now()
        db.session.commit()
        flash('回复提交成功！', 'success')
        return redirect(url_for('manage_feedbacks'))
    return render_template('admin_reply_to_feedback.html', feedback=feedback)


with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
