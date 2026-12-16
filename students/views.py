
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from .models import Student, Attendance


# Course-wise maximum semesters
COURSE_SEMESTERS = {
    'B.Tech CSE': 8,
    'B.Tech ECE': 8,
    'B.Tech Mechanical': 8,
    'BCA': 6,
    'MCA': 4,
    'BBA': 6,
    'MBA': 4,

    # Existing database courses
    'B.Tech': 8,
    'b.tech': 8,
    'wd': 6,
}


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@login_required(login_url='login')
def dashboard(request):
    students = Student.objects.count()
    total_attendance = Attendance.objects.count()
    present = Attendance.objects.filter(status='Present').count()
    absent = Attendance.objects.filter(status='Absent').count()

    recent_students = Student.objects.all().order_by('-id')[:5]

    recent_attendance = Attendance.objects.select_related(
        'student'
    ).order_by('-date', '-id')[:5]

    return render(request, 'students/dashboard.html', {
        'students': students,
        'total_attendance': total_attendance,
        'present': present,
        'absent': absent,
        'recent_students': recent_students,
        'recent_attendance': recent_attendance,
    })


# --------------------------------------------------
# ADD STUDENT
# --------------------------------------------------

@login_required(login_url='login')
def add_student(request):

    if request.method == 'POST':

        student_id = request.POST.get('student_id', '').strip()
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        course = request.POST.get('course', '').strip()
        semester = request.POST.get('semester', '').strip()
        date_value = request.POST.get('date_of_birth', '').strip()
        address = request.POST.get('address', '').strip()

        # Required fields validation
        if not all([
            student_id, name, email, phone,
            course, semester, date_value, address
        ]):
            return render(request, 'students/add_student.html', {
                'error': 'Please fill all fields.'
            })

        # Maximum length validation
        if len(student_id) > 20 or len(name) > 100:
            return render(request, 'students/add_student.html', {
                'error': 'Student ID or name is too long.'
            })

        if len(email) > 254 or len(phone) > 15 or len(course) > 100:
            return render(request, 'students/add_student.html', {
                'error': 'One or more fields exceed the allowed length.'
            })

        # Email validation
        try:
            validate_email(email)
        except ValidationError:
            return render(request, 'students/add_student.html', {
                'error': 'Please enter a valid email address.'
            })

        # Phone validation
        phone_digits = phone.lstrip('+')

        if not phone_digits.isdigit() or not 10 <= len(phone_digits) <= 15:
            return render(request, 'students/add_student.html', {
                'error': 'Please enter a valid phone number.'
            })

        # Course validation
        if course not in COURSE_SEMESTERS:
            return render(request, 'students/add_student.html', {
                'error': 'Please select a valid course.'
            })

        # Semester validation
        if not semester.isdigit():
            return render(request, 'students/add_student.html', {
                'error': 'Please select a valid semester.'
            })

        if not 1 <= int(semester) <= COURSE_SEMESTERS[course]:
            return render(request, 'students/add_student.html', {
                'error': f'{course} has only {COURSE_SEMESTERS[course]} semesters.'
            })

        # Date of birth validation
        date_of_birth = parse_date(date_value)

        if date_of_birth is None:
            return render(request, 'students/add_student.html', {
                'error': 'Please enter a valid date of birth.'
            })

        if date_of_birth > timezone.localdate():
            return render(request, 'students/add_student.html', {
                'error': 'Date of birth cannot be in the future.'
            })

        # Duplicate Student ID validation
        if Student.objects.filter(student_id=student_id).exists():
            return render(request, 'students/add_student.html', {
                'error': 'Student ID already exists.'
            })

        # Duplicate email validation
        if Student.objects.filter(email__iexact=email).exists():
            return render(request, 'students/add_student.html', {
                'error': 'Email already exists.'
            })

        # Save student
        Student.objects.create(
            student_id=student_id,
            name=name,
            email=email,
            phone=phone,
            course=course,
            semester=int(semester),
            date_of_birth=date_of_birth,
            address=address
        )

        messages.success(request, 'Student added successfully!')
        return redirect('student_list')

    return render(request, 'students/add_student.html')


# --------------------------------------------------
# STUDENT LIST
# --------------------------------------------------

@login_required(login_url='login')
def student_list(request):

    query = request.GET.get('q', '').strip()

    if query:
        students = (
            Student.objects.filter(name__icontains=query) |
            Student.objects.filter(student_id__icontains=query) |
            Student.objects.filter(email__icontains=query) |
            Student.objects.filter(course__icontains=query)
        )
    else:
        students = Student.objects.all()

    return render(request, 'students/student_list.html', {
        'students': students,
        'query': query
    })


# --------------------------------------------------
# STUDENT DETAIL
# --------------------------------------------------

@login_required(login_url='login')
def student_detail(request, id):

    student = get_object_or_404(Student, id=id)

    attendance_records = Attendance.objects.filter(student=student)

    total_classes = attendance_records.count()
    present = attendance_records.filter(status='Present').count()
    absent = attendance_records.filter(status='Absent').count()

    if total_classes > 0:
        attendance_percentage = round(
            (present / total_classes) * 100, 2
        )
    else:
        attendance_percentage = 0

    return render(request, 'students/student_detail.html', {
        'student': student,
        'total_classes': total_classes,
        'present': present,
        'absent': absent,
        'attendance_percentage': attendance_percentage,
    })


# --------------------------------------------------
# EDIT STUDENT
# --------------------------------------------------

@login_required(login_url='login')
def edit_student(request, id):

    student = get_object_or_404(Student, id=id)

    if request.method == 'POST':

        student_id = request.POST.get('student_id', '').strip()
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        course = request.POST.get('course', '').strip()
        semester = request.POST.get('semester', '').strip()
        date_value = request.POST.get('date_of_birth', '').strip()
        address = request.POST.get('address', '').strip()

        # Required fields validation
        if not all([
            student_id, name, email, phone,
            course, semester, date_value, address
        ]):
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Please fill all fields.'
            })

        # Maximum length validation
        if len(student_id) > 20 or len(name) > 100:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Student ID or name is too long.'
            })

        if len(email) > 254 or len(phone) > 15 or len(course) > 100:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'One or more fields exceed the allowed length.'
            })

        # Email validation
        try:
            validate_email(email)
        except ValidationError:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Please enter a valid email address.'
            })

        # Phone validation
        phone_digits = phone.lstrip('+')

        if not phone_digits.isdigit() or not 10 <= len(phone_digits) <= 15:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Please enter a valid phone number.'
            })

        # Course validation
        if course not in COURSE_SEMESTERS:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Please select a valid course.'
            })

        # Semester validation
        if not semester.isdigit():
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Please select a valid semester.'
            })

        if not 1 <= int(semester) <= COURSE_SEMESTERS[course]:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': f'{course} has only {COURSE_SEMESTERS[course]} semesters.'
            })

        # Date of birth validation
        date_of_birth = parse_date(date_value)

        if date_of_birth is None:
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Please enter a valid date of birth.'
            })

        if date_of_birth > timezone.localdate():
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Date of birth cannot be in the future.'
            })

        # Duplicate Student ID validation
        if Student.objects.filter(
            student_id=student_id
        ).exclude(id=student.id).exists():
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Student ID already exists.'
            })

        # Duplicate email validation
        if Student.objects.filter(
            email__iexact=email
        ).exclude(id=student.id).exists():
            return render(request, 'students/edit_student.html', {
                'student': student,
                'error': 'Email already exists.'
            })

        # Update student details
        student.student_id = student_id
        student.name = name
        student.email = email
        student.phone = phone
        student.course = course
        student.semester = int(semester)
        student.date_of_birth = date_of_birth
        student.address = address

        student.save()

        messages.success(request, 'Student updated successfully!')
        return redirect('student_list')

    return render(request, 'students/edit_student.html', {
        'student': student
    })


# --------------------------------------------------
# DELETE STUDENT
# --------------------------------------------------

@login_required(login_url='login')
@require_POST
def delete_student(request, id):

    student = get_object_or_404(Student, id=id)

    student.delete()

    messages.success(request, 'Student deleted successfully!')

    return redirect('student_list')


# --------------------------------------------------
# USER LOGIN
# --------------------------------------------------

def user_login(request):

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('dashboard')

        return render(request, 'students/login.html', {
            'error': 'Invalid username or password'
        })

    return render(request, 'students/login.html')


# --------------------------------------------------
# USER LOGOUT
# --------------------------------------------------

@login_required(login_url='login')
@require_POST
def user_logout(request):

    logout(request)

    return redirect('login')


# --------------------------------------------------
# ADD ATTENDANCE
# --------------------------------------------------

@login_required(login_url='login')
def add_attendance(request):

    students = Student.objects.all()

    if request.method == 'POST':

        student_id = request.POST.get('student', '').strip()
        date_value = request.POST.get('date', '').strip()
        status = request.POST.get('status', '').strip()

        # Required fields validation
        if not student_id or not date_value or not status:
            return render(request, 'students/add_attendance.html', {
                'students': students,
                'error': 'Please fill all fields.'
            })

        # Student ID validation
        if not student_id.isdigit():
            return render(request, 'students/add_attendance.html', {
                'students': students,
                'error': 'Invalid student selected.'
            })

        # Check student exists
        student = get_object_or_404(Student, id=student_id)

        # Date validation
        attendance_date = parse_date(date_value)

        if attendance_date is None:
            return render(request, 'students/add_attendance.html', {
                'students': students,
                'error': 'Please enter a valid date.'
            })

        # Status validation
        if status not in ['Present', 'Absent']:
            return render(request, 'students/add_attendance.html', {
                'students': students,
                'error': 'Invalid attendance status.'
            })

        # Prevent duplicate attendance
        already_exists = Attendance.objects.filter(
            student=student,
            date=attendance_date
        ).exists()

        if already_exists:
            return render(request, 'students/add_attendance.html', {
                'students': students,
                'error': 'Attendance for this student on this date already exists.'
            })

        # Save attendance
        Attendance.objects.create(
            student=student,
            date=attendance_date,
            status=status
        )

        messages.success(request, 'Attendance added successfully!')

        return redirect('attendance_list')

    return render(request, 'students/add_attendance.html', {
        'students': students
    })


# --------------------------------------------------
# ATTENDANCE LIST
# --------------------------------------------------

@login_required(login_url='login')
def attendance_list(request):

    attendance = Attendance.objects.select_related(
        'student'
    ).all().order_by('-date')

    return render(request, 'students/attendance_list.html', {
        'attendance': attendance
    })


# --------------------------------------------------
# EDIT ATTENDANCE
# --------------------------------------------------

@login_required(login_url='login')
def edit_attendance(request, id):

    attendance = get_object_or_404(Attendance, id=id)
    students = Student.objects.all()

    if request.method == 'POST':

        student_id = request.POST.get('student', '').strip()
        date_value = request.POST.get('date', '').strip()
        status = request.POST.get('status', '').strip()

        # Required fields validation
        if not student_id or not date_value or not status:
            return render(request, 'students/edit_attendance.html', {
                'attendance': attendance,
                'students': students,
                'error': 'Please fill all fields.'
            })

        # Student ID validation
        if not student_id.isdigit():
            return render(request, 'students/edit_attendance.html', {
                'attendance': attendance,
                'students': students,
                'error': 'Invalid student selected.'
            })

        # Check student exists
        student = get_object_or_404(Student, id=student_id)

        # Date validation
        attendance_date = parse_date(date_value)

        if attendance_date is None:
            return render(request, 'students/edit_attendance.html', {
                'attendance': attendance,
                'students': students,
                'error': 'Please enter a valid date.'
            })

        # Status validation
        if status not in ['Present', 'Absent']:
            return render(request, 'students/edit_attendance.html', {
                'attendance': attendance,
                'students': students,
                'error': 'Invalid attendance status.'
            })

        # Prevent duplicate attendance
        already_exists = Attendance.objects.filter(
            student=student,
            date=attendance_date
        ).exclude(id=attendance.id).exists()

        if already_exists:
            return render(request, 'students/edit_attendance.html', {
                'attendance': attendance,
                'students': students,
                'error': 'Attendance for this student on this date already exists.'
            })

        # Update attendance
        attendance.student = student
        attendance.date = attendance_date
        attendance.status = status

        attendance.save()

        messages.success(request, 'Attendance updated successfully!')

        return redirect('attendance_list')

    return render(request, 'students/edit_attendance.html', {
        'attendance': attendance,
        'students': students
    })


# --------------------------------------------------
# DELETE ATTENDANCE
# --------------------------------------------------

@login_required(login_url='login')
@require_POST
def delete_attendance(request, id):

    attendance = get_object_or_404(Attendance, id=id)

    attendance.delete()

    messages.success(request, 'Attendance deleted successfully!')

    return redirect('attendance_list')


# --------------------------------------------------
# ATTENDANCE REPORT
# --------------------------------------------------

@login_required(login_url='login')
def attendance_report(request, id):

    student = get_object_or_404(Student, id=id)

    attendance_records = Attendance.objects.filter(
        student=student
    ).order_by('-date')

    total_classes = attendance_records.count()

    present = attendance_records.filter(
        status='Present'
    ).count()

    absent = attendance_records.filter(
        status='Absent'
    ).count()

    if total_classes > 0:
        attendance_percentage = round(
            (present / total_classes) * 100, 2
        )
    else:
        attendance_percentage = 0

    return render(
        request,
        'students/attendance_report.html',
        {
            'student': student,
            'attendance_records': attendance_records,
            'total_classes': total_classes,
            'present': present,
            'absent': absent,
            'attendance_percentage': attendance_percentage,
        }
    )
