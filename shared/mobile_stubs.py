from core.auth import database_unavailable


def register_mobile_stub_routes(app):
    @app.post('/api/mobile-login')
    def mobile_login():
        return database_unavailable()

    @app.post('/api/mobile/superadmin/admins/<int:uid>/archive')
    def mobile_superadmin_archive_admin(uid):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/admins/<int:uid>/reset-password')
    def mobile_superadmin_reset_admin_password(uid):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/register-admin')
    def mobile_superadmin_register_admin():
        return database_unavailable()

    @app.post('/api/mobile/superadmin/admins/<int:uid>/restore')
    def mobile_superadmin_restore_admin(uid):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/admins/<int:uid>/delete-permanent')
    def mobile_superadmin_delete_admin_permanent(uid):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/archive')
    def mobile_superadmin_archive_teacher(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/restore')
    def mobile_superadmin_restore_teacher(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/delete-permanent')
    def mobile_superadmin_delete_teacher_permanent(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/students/<int:student_id>/archive')
    def mobile_superadmin_archive_student(student_id):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/students/<int:student_id>/delete-permanent')
    def mobile_superadmin_delete_student_permanent(student_id):
        return database_unavailable()

    @app.post('/api/mobile/superadmin/activities/<int:activity_id>/update')
    def mobile_superadmin_update_activity(activity_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/teachers/<int:teacher_id>/archive')
    def mobile_admin_archive_teacher(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/teachers/<int:teacher_id>/delete')
    def mobile_admin_delete_teacher(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/teachers/add')
    def mobile_admin_add_teacher():
        return database_unavailable()

    @app.post('/api/mobile/admin/teachers/<int:teacher_id>/update')
    def mobile_admin_update_teacher(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/teachers/<int:teacher_id>/restore')
    def mobile_admin_restore_teacher(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/teachers/<int:teacher_id>/delete-permanent')
    def mobile_admin_delete_teacher_permanent(teacher_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/approve')
    def mobile_admin_approve_enrollment(enrollment_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/reject')
    def mobile_admin_reject_enrollment(enrollment_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/delete')
    def mobile_admin_delete_enrollment(enrollment_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/enrollments/add')
    def mobile_admin_add_enrollment():
        return database_unavailable()

    @app.post('/api/mobile/admin/students/<int:student_id>/archive')
    def mobile_admin_archive_student(student_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/students/<int:student_id>/graduate')
    def mobile_admin_graduate_student(student_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/students/<int:student_id>/delete')
    def mobile_admin_delete_graduated_student(student_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/student-accounts/<int:user_id>/activate')
    def mobile_admin_activate_student_account(user_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/student-accounts/<int:user_id>/deactivate')
    def mobile_admin_deactivate_student_account(user_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/student-accounts/<int:user_id>/delete')
    def mobile_admin_delete_student_account(user_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/student-accounts/<int:user_id>/update')
    def mobile_admin_update_student_account(user_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/students/<int:student_id>/restore')
    def mobile_admin_restore_archived_student(student_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/students/<int:student_id>/delete-permanent')
    def mobile_admin_delete_archived_student_permanent(student_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/reports/<int:report_id>/delete')
    def mobile_admin_delete_report(report_id):
        return database_unavailable()

    @app.post('/api/mobile/admin/profile/update')
    def mobile_admin_update_profile():
        return database_unavailable()

    @app.post('/api/mobile/teacher/attendance/save')
    def mobile_teacher_save_attendance():
        return database_unavailable()

    @app.post('/api/mobile/teacher/reports/submit')
    def mobile_teacher_submit_report():
        return database_unavailable()

    @app.route('/api/students')
    def api_students():
        return database_unavailable()
