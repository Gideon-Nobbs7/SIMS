from django.core.management.base import BaseCommand

from rbac.models import Page, Permission, Role, RolePage, RolePermission


class Command(BaseCommand):
    help = "Setup complete RBAC roles, permissions, and pages for entire system"

    def handle(self, *args, **options):
        self.stdout.write("Setting up complete RBAC system...")

        # ==================== CREATE ROLES ====================
        self.stdout.write("\n[1/5] Creating roles...")
        
        admin_role, _ = Role.objects.get_or_create(
            name="Admin",
            defaults={
                "custom_name": "Administrator",
                "description": "Full system access - all modules"
            }
        )

        transport_manager_role, _ = Role.objects.get_or_create(
            name="Transport Manager",
            defaults={
                "custom_name": "Transport Manager",
                "description": "Manages transportation, buses, drivers, routes, fuel, repairs"
            }
        )

        driver_role, _ = Role.objects.get_or_create(
            name="Driver",
            defaults={
                "custom_name": "Driver",
                "description": "View assigned routes and trips, update GPS location"
            }
        )

        teacher_role, _ = Role.objects.get_or_create(
            name="Teacher",
            defaults={
                "custom_name": "Teacher",
                "description": "Access to class management and student records"
            }
        )

        student_role, _ = Role.objects.get_or_create(
            name="Student",
            defaults={
                "custom_name": "Student",
                "description": "Access to personal dashboards, assignments, and transport booking"
            }
        )

        applicant_role, _ = Role.objects.get_or_create(
            name="Applicant",
            defaults={
                "custom_name": "Applicant",
                "description": "Access to admission portal and enrollment"
            }
        )

        parent_role, _ = Role.objects.get_or_create(
            name="Parent/Guardian",
            defaults={
                "custom_name": "Parent/Guardian",
                "description": "View child information, progress, and transport details"
            }
        )

        accountant_role, _ = Role.objects.get_or_create(
            name="Accountant",
            defaults={
                "custom_name": "Accountant",
                "description": "Manage fuel requests, repair invoices, and financial approvals"
            }
        )

        self.stdout.write(self.style.SUCCESS(f"✓ Created 8 roles"))


        # ==================== CREATE PERMISSIONS ====================
        self.stdout.write("\n[2/5] Creating permissions...")
        
        permissions_data = [
            # ============ AUTHENTICATION ENDPOINTS ============
            {
                "name": "auth_signup",
                "custom_name": "User Signup",
                "api_path": "/auth/signup",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "description": "Public signup for applicants"
            },
            {
                "name": "auth_admin_signup",
                "custom_name": "Admin Signup",
                "api_path": "/auth/admin/signup",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "description": "Create admin users - Admin only"
            },
            {
                "name": "auth_login",
                "custom_name": "Login",
                "api_path": "/auth/login",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "User authentication"
            },
            {
                "name": "auth_logout",
                "custom_name": "Logout",
                "api_path": "/auth/logout",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "User logout"
            },
            {
                "name": "auth_refresh_token",
                "custom_name": "Refresh Token",
                "api_path": "/auth/refresh_token",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Refresh JWT token"
            },
            {
                "name": "auth_token_verify",
                "custom_name": "Verify Token",
                "api_path": "/auth/token/verify",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Verify JWT token validity"
            },
            {
                "name": "auth_list_admin",
                "custom_name": "List Admins",
                "api_path": "/auth/list/admin",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View all admin users - Admin only"
            },
            {
                "name": "auth_list_drivers",
                "custom_name": "List Drivers",
                "api_path": "/auth/list/drivers",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View all driver users"
            },
            {
                "name": "auth_password_reset",
                "custom_name": "Password Reset Request",
                "api_path": "/auth/password/reset",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Request password reset"
            },
            {
                "name": "auth_password_reset_confirm",
                "custom_name": "Password Reset Confirm",
                "api_path": "/auth/password/reset/confirm",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Confirm password reset with code"
            },
            {
                "name": "auth_otp_verify",
                "custom_name": "Verify OTP",
                "api_path": "/auth/otp/verify",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/auth/otp/verify/\d+$",
                "description": "Verify OTP code"
            },
            {
                "name": "auth_otp_resend",
                "custom_name": "Resend OTP",
                "api_path": "/auth/otp/resend",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/auth/otp/resend/\d+$",
                "description": "Resend OTP code"
            },

            # ============ ENROLLMENT ENDPOINTS ============
            {
                "name": "enrollment_emergency",
                "custom_name": "Manage Emergency Contacts",
                "api_path": "/enrollment/emergency",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD emergency contact information"
            },
            {
                "name": "enrollment_guardian",
                "custom_name": "Manage Guardians",
                "api_path": "/enrollment/guardian",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD parent/guardian information"
            },
            {
                "name": "enrollment_interview",
                "custom_name": "Manage Interviews",
                "api_path": "/enrollment/interview",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD interview scores and records"
            },
            {
                "name": "enrollment_student",
                "custom_name": "Manage Student Records",
                "api_path": "/enrollment/student",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD student enrollment records - Applicant and Student can only access their own"
            },
            {
                "name": "enrollment_admission_list",
                "custom_name": "View All Admissions",
                "api_path": "/enrollment/admission",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View all admission applications - Admin, Teacher, Applicant, Student"
            },
            {
                "name": "enrollment_my_admissions",
                "custom_name": "View My Admissions",
                "api_path": "/enrollment/admissions/me",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View own admission applications"
            },
            {
                "name": "enrollment_get_application",
                "custom_name": "View Application Details",
                "api_path": "/enrollment/get_application",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/get_application/\d+$",
                "description": "View specific admission application by ID"
            },
            {
                "name": "enrollment_student_by_admission",
                "custom_name": "View Student by Admission ID",
                "api_path": "/enrollment/student/adm",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/student/adm/\d+$",
                "description": "View student details by admission ID"
            },
            {
                "name": "enrollment_emergency_by_admission",
                "custom_name": "View Emergency Contact by Admission ID",
                "api_path": "/enrollment/emergency/adm",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/emergency/adm/\d+$",
                "description": "View emergency contact by admission ID"
            },
            {
                "name": "enrollment_guardian_by_admission",
                "custom_name": "View Guardian by Admission ID",
                "api_path": "/enrollment/guardian/adm",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/guardian/adm/\d+$",
                "description": "View guardian details by admission ID"
            },
            {
                "name": "enrollment_interview_by_admission",
                "custom_name": "View Interview by Admission ID",
                "api_path": "/enrollment/interview/adm",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/interview/adm/\d+$",
                "description": "View interview details by admission ID"
            },
            {
                "name": "enrollment_remark_by_admission",
                "custom_name": "View/Add Remarks by Admission ID",
                "api_path": "/enrollment/remark",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/remark/\d+$",
                "description": "View or add remarks to specific admission"
            },
            {
                "name": "enrollment_uploads_by_admission",
                "custom_name": "Manage Uploads by Admission ID",
                "api_path": "/enrollment/uploads/adm",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/uploads/adm/\d+$",
                "description": "Manage document uploads for specific admission"
            },
            {
                "name": "enrollment_delete_upload",
                "custom_name": "Delete Upload by ID",
                "api_path": "/enrollment/uploads",
                "method": "DELETE",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/enrollment/uploads/\d+$",
                "description": "Delete a specific uploaded document"
            },
            {
                "name": "enrollment_admitted_students",
                "custom_name": "View Admitted Students",
                "api_path": "/enrollment/admission/admitted",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "List all admitted students"
            },
            {
                "name": "enrollment_submit",
                "custom_name": "Submit Application",
                "api_path": "/enrollment/submit",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Submit enrollment application"
            },
            {
                "name": "enrollment_update_status",
                "custom_name": "Update Admission Status",
                "api_path": "/enrollment/update_status",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Update application status (Accept/Reject) - Admin only"
            },
            {
                "name": "enrollment_uploads",
                "custom_name": "Manage Document Uploads",
                "api_path": "/enrollment/uploads",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "Upload and manage application documents"
            },
            {
                "name": "enrollment_remarks",
                "custom_name": "Manage Remarks",
                "api_path": "/enrollment/remark/",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "Add/view remarks on applications"
            },
            {
                "name": "enrollment_adm_package",
                "custom_name": "View Admission Package",
                "api_path": "/enrollment/adm/package",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View admission package details"
            },

            # ============ BOOTSTRAP ENDPOINTS (Open to all authenticated users) ============
            {
                "name": "bootstrap_nations",
                "custom_name": "Manage Nationalities",
                "api_path": "/bootstrap/nations",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD nationality data - accessible to all users"
            },
            {
                "name": "bootstrap_relationship",
                "custom_name": "Manage Relationships",
                "api_path": "/bootstrap/relationship",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD relationship types - accessible to all users"
            },
            {
                "name": "bootstrap_klass",
                "custom_name": "Manage School Classes",
                "api_path": "/bootstrap/klass",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD school class/grade data - accessible to all users"
            },
            {
                "name": "bootstrap_status",
                "custom_name": "Manage Status Types",
                "api_path": "/bootstrap/status",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD status configurations - accessible to all users"
            },
            {
                "name": "bootstrap_subject",
                "custom_name": "Manage Subjects",
                "api_path": "/bootstrap/subject",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD subject data - accessible to all users"
            },
            {
                "name": "bootstrap_setup",
                "custom_name": "Bootstrap Setup",
                "api_path": "/bootstrap/setup",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "Initial system setup and configuration - accessible to all users"
            },
            {
                "name": "bootstrap_status_transition",
                "custom_name": "Manage Status Transitions",
                "api_path": "/bootstrap/status-transition",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD status transition rules - accessible to all users"
            },
            {
                "name": "bootstrap_Noneable_klass",
                "custom_name": "View Noneable Classes",
                "api_path": "/bootstrap/Noneable/klass",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View classes that allow None values - accessible to all users"
            },

            # ============ TRANSPORTATION ENDPOINTS ============
            {
                "name": "transport_bus",
                "custom_name": "Manage Buses",
                "api_path": "/transport/bus",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD bus fleet management"
            },
            {
                "name": "transport_drivers",
                "custom_name": "Manage Drivers",
                "api_path": "/transport/drivers",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD driver information"
            },
            {
                "name": "transport_driver_trip",
                "custom_name": "Manage Driver Trips",
                "api_path": "/transport/drivertrip",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD driver trip assignments"
            },
            {
                "name": "transport_driver_bus_route",
                "custom_name": "Manage Driver Bus Routes",
                "api_path": "/transport/driverbusroute",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "Assign drivers to bus routes"
            },
            {
                "name": "transport_gps",
                "custom_name": "GPS Tracking",
                "api_path": "/transport/gps",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "View and update GPS tracking data"
            },
            {
                "name": "transport_onboard",
                "custom_name": "Manage Onboarding",
                "api_path": "/transport/onboard",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "Student onboarding for transport"
            },
            {
                "name": "transport_route",
                "custom_name": "Manage Routes",
                "api_path": "/transport/route",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD transport routes"
            },
            {
                "name": "transport_tariff",
                "custom_name": "Manage Tariffs",
                "api_path": "/transport/tariff",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD transport pricing"
            },
            {
                "name": "transport_type",
                "custom_name": "Manage Transport Types",
                "api_path": "/transport/transporttype",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD transport vehicle types"
            },
            {
                "name": "transport_book",
                "custom_name": "Book Transport",
                "api_path": "/transport/book",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Book transport service"
            },
            {
                "name": "transport_my_bookings",
                "custom_name": "View My Bookings",
                "api_path": "/transport/book/me",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View own transport bookings"
            },
            {
                "name": "transport_book_routes",
                "custom_name": "View Available Routes",
                "api_path": "/transport/book/routes",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View available transport routes for booking"
            },
            {
                "name": "transport_book_trips",
                "custom_name": "View Route Trips",
                "api_path": "/transport/book/routes/trip",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/transport/book/routes/trip/\d+$",
                "description": "View trips for a specific route"
            },

            # ============ FUEL MANAGEMENT ============
            {
                "name": "fuel_requests",
                "custom_name": "Manage Fuel Requests",
                "api_path": "/transport/fuel-requests",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD fuel requests"
            },
            {
                "name": "fuel_approve",
                "custom_name": "Approve Fuel Requests",
                "api_path": "/transport/process-fuel-requests",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "regex_path": r"^/transport/process-fuel-requests/\s+$",
                "description": "Approve/reject fuel requests"
            },
            {
                "name": "fuel_coupons",
                "custom_name": "Manage Fuel Coupons",
                "api_path": "/transport/fuel-coupons",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD fuel coupons"
            },
            {
                "name": "fuel_redeem",
                "custom_name": "Redeem Fuel Coupon",
                "api_path": "/transport/fuel-coupons/redeem",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Redeem a fuel coupon"
            },

            # ============ REPAIRS MANAGEMENT ============
            {
                "name": "repair_requests",
                "custom_name": "Manage Repair Requests",
                "api_path": "/transport/repair-requests",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD maintenance/repair requests"
            },
            {
                "name": "repair_approve",
                "custom_name": "Approve Repair Requests",
                "api_path": "/transport/process-repair-requests",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "regex_path": r"^/transport/process-repair-requests/\s+$",
                "description": "Approve/reject repair requests"
            },
            {
                "name": "repair_verify",
                "custom_name": "Verify Repairs",
                "api_path": "/transport/repair-verify",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "Verify completed repairs"
            },
            {
                "name": "repair_invoice",
                "custom_name": "Manage Repair Invoices",
                "api_path": "/transport/repair-invoice",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "description": "CRUD repair invoices and costs"
            },
            {
                "name": "repair_invoice_delete",
                "custom_name": "Manage Repair Invoices",
                "api_path": "/transport/repair-invoice-delete",
                "method": "*",
                "wildcard": True,
                "open": 1,
                "regex_path": r"^/transport/repair-invoice-delete/\d+$",
                "description": "CRUD repair invoices and costs"
            },

            # ============ RBAC ENDPOINTS (Admin only) ============
            {
                "name": "rbac_all_roles",
                "custom_name": "CRUD Roles",
                "api_path": "/rbac/roles",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/rbac/roles/\d+$",
                "description": "View all security roles - Admin only"
            },
            {
                "name": "rbac_all_permissions",
                "custom_name": "CRUD Permissions",
                "api_path": "/rbac/permissions",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "description": "View own permissions and access rights"
            },
            {
                "name": "rbac_all_pages",
                "custom_name": "CRUD Pages",
                "api_path": "/rbac/pages",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "description": "View own permissions and access rights"
            },
            {
                "name": "rbac_view_my_permissions",
                "custom_name": "View My Permissions",
                "api_path": "/rbac/me",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View own permissions and access rights"
            },
            {
                "name": "rbac_detail_permissions_role",
                "custom_name": "Detail Permissions to Role",
                "api_path": "/rbac/roles/permissions",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "description": "Detail API permissions to a role - Admin only"
            },
            {
                "name": "rbac_assign_permissions_role",
                "custom_name": "Assign Permissions to Role",
                "api_path": "/rbac/roles/permissions",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/rbac/roles/permissions/\d+",
                "description": "Assign API permissions to a role - Admin only"
            },
            {
                "name": "rbac_detail_pages_role",
                "custom_name": "Detail Pages to Role",
                "api_path": "/rbac/roles/pages",
                "method": "*",
                "wildcard": False,
                "open": 1,
                "regex_path": r"^/rbac/roles/pages/\d+",
                "description": "Detail API pages to a role - Admin only"
            },
            {
                "name": "rbac_assign_pages_role",
                "custom_name": "Assign Pages to Role",
                "api_path": "/rbac/roles/pages",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Assign API pages to a role - Admin only"
            },
            {
                "name": "rbac_assign_user_role",
                "custom_name": "Assign User to Role",
                "api_path": "/rbac/users/roles",
                "method": "POST",
                "wildcard": False,
                "open": 1,
                "description": "Assign a role to a user - Admin only"
            },
            {
                "name": "rbac_user_permissions",
                "custom_name": "Get Permissions",
                "api_path": "/rbac/permissions/me",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View own permissions and access rights"
            },
            {
                "name": "rbac_user_pages",
                "custom_name": "Get pages",
                "api_path": "/rbac/pages/me",
                "method": "GET",
                "wildcard": False,
                "open": 1,
                "description": "View own permissions and access rights"
            },
        ]

        created_permissions = {}
        for perm_data in permissions_data:
            perm, created = Permission.objects.get_or_create(
                name=perm_data["name"],
                defaults=perm_data
            )
            created_permissions[perm_data["name"]] = perm
        
        self.stdout.write(self.style.SUCCESS(f"✓ Created {len(permissions_data)} permissions"))


        # ==================== CREATE PAGES ====================
        self.stdout.write("\n[3/5] Creating pages...")
        
        # Pages data - maintaining the same structure as Gideon.js
        pages_to_create = [
            {
                'name': 'upload',
                'custom_name': 'Upload',
                'route': '/admin/upload',
                'parent': None,
                'order': 1,
                'display': 0,
                'icon': 'fas fa-upload',
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Upload files and documents to the system'
            },
            {
                'name': 'my_applications',
                'custom_name': 'Student Application',
                'route': '/applicant/my_applications',
                'parent': None,
                'order': 1,
                'display': 1,
                'icon': 'fas fa-home',
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View and manage your student applications'
            },
            {
                'name': 'my_transport',
                'custom_name': 'My Transport',
                'route': '/applicant/my_transport',
                'parent': None,
                'order': 1,
                'display': 1,
                'icon': 'fa fa-car',
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View and book transport services'
            },
            {
                'name': 'users',
                'custom_name': 'Users',
                'route': '/admin/users',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-users',
                'block': 0,
                'open': 0,
                'description': 'Manage system users and their accounts'
            },
            {
                'name': 'roles',
                'custom_name': 'Roles',
                'route': '/admin/roles',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Manage user roles and their permissions'
            },
            {
                'name': 'pages',
                'custom_name': 'Pages',
                'route': '/admin/pages',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Manage page access and visibility'
            },
            {
                'name': 'permissions',
                'custom_name': 'Permissions',
                'route': '/admin/permissions',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Manage API endpoint permissions'
            }, # online_admissions
            {
                'name': 'userRoles',
                'custom_name': 'User Roles',
                'route': '/admin/user_roles',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Assign roles to users'
            },
            {
                'name': 'rolePermissions',
                'custom_name': 'Role Permissions',
                'route': '/admin/role_permissions',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Assign permissions to roles'
            },
            {
                'name': 'rolePages',
                'custom_name': 'Role Pages',
                'route': '/admin/role_pages',
                'parent': 'User Management',
                'order': 9,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Assign pages to roles'
            },
            {
                'name': 'form',
                'custom_name': 'Student Application',
                'route': '/applicant/form',
                'parent': None,
                'order': 2,
                'display': 0,
                'icon': 'fas fa-file-alt',
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Fill out student application form'
            },
            {
                'name': 'draft',
                'custom_name': 'Draft',
                'route': '/admin/draft',
                'parent': 'Online Admissions',
                'order': 4,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-user-shield',
                'block': 0,
                'open': 0,
                'description': 'View applications in draft status'
            },
            {
                'name': 'pending',
                'custom_name': 'Pending',
                'route': '/admin/pending',
                'parent': 'Online Admissions',
                'order': 4,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View applications pending review'
            },
            {
                'name': 'verified',
                'custom_name': 'Verified',
                'route': '/admin/verified',
                'parent': 'Online Admissions',
                'order': 4,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View verified applications'
            },
            {
                'name': 'approved',
                'custom_name': 'Approved',
                'route': '/admin/approved',
                'parent': 'Online Admissions',
                'order': 4,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View approved applications'
            },
            {
                'name': 'admitted',
                'custom_name': 'Admitted',
                'route': '/admin/admitted',
                'parent': 'Online Admissions',
                'order': 4,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View admitted students'
            },
            {
                'name': 'rejected',
                'custom_name': 'Rejected',
                'route': '/admin/rejected',
                'parent': 'Online Admissions',
                'order': 4,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'View rejected applications'
            },
            {
                'name': 'bus_tracking',
                'custom_name': 'Bus Tracking',
                'route': '/admin/bus_tracking',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': 'fas fa-map-marker',
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Track bus locations in real-time'
            },
            {
                'name': 'buses',
                'custom_name': 'Buses',
                'route': '/admin/buses',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': None,
                'block': 0,
                'open': 0,
                'description': 'Manage bus fleet and vehicle information'
            },
            {
                'name': 'drivers',
                'custom_name': 'Drivers',
                'route': '/admin/drivers',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'Manage driver information and assignments'
            },
            {
                'name': 'routes',
                'custom_name': 'Routes',
                'route': '/admin/routes',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'Manage transport routes and stops'
            },
            {
                'name': 'driver_bus_routes',
                'custom_name': 'Driver Bus Routes',
                'route': '/admin/driver_bus_routes',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'Assign drivers to bus routes'
            },
            {
                'name': 'transport_types',
                'custom_name': 'Transport Types',
                'route': '/admin/transport_types',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'Manage different types of transport vehicles'
            },
            {
                'name': 'transport_tariffs',
                'custom_name': 'Transport Tariffs',
                'route': '/admin/transport_tariffs',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'Manage transport pricing and tariffs'
            },
            {
                'name': 'coupons',
                'custom_name': 'Fuel Coupons',
                'route': '/admin/generated_fuel_coupons',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View and manage generated fuel coupons'
            },
            {
                'name': 'my_fuel_requests',
                'custom_name': 'My Fuel Requests',
                'route': '/admin/my_fuel_requests',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View your fuel requests'
            },
            {
                'name': 'fuel_requests_L1',
                'custom_name': 'New Fuel Requests',
                'route': '/admin/pending_L1_approval',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View and approve new fuel requests (Level 1)'
            },
            {
                'name': 'fuel_requests_L2',
                'custom_name': 'Pending L2 Fuel',
                'route': '/admin/pending_L2_approval',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View and approve fuel requests (Level 2)'
            },
            {
                'name': 'all_fuel_requests',
                'custom_name': 'All Fuel Requests',
                'route': '/admin/all_fuel_requests',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View all fuel requests and their statuses'
            },
            {
                'name': 'my_maintenance_requests',
                'custom_name': 'My Maintenance',
                'route': '/admin/my_maintenance_requests',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View your maintenance requests'
            },
            {
                'name': 'pending_maintenance_requests',
                'custom_name': 'Pending Maintenance',
                'route': '/admin/pending_maintenance_requests',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View and approve pending maintenance requests'
            },
            {
                'name': 'all_maintenance_requests',
                'custom_name': 'All Maintenance',
                'route': '/admin/all_maintenance_requests',
                'parent': 'Transport',
                'order': 7,
                'display': 1,
                'icon': None,
                'parent_icon': 'fas fa-bus',
                'block': 0,
                'open': 0,
                'description': 'View all maintenance requests and their statuses'
            },
            # BOT
            {
                "name": "bot_items",
                "custom_name": "Categories & Items",
                "description": "Manage item categories and individual items used within the system.",
                "route": "/admin/bot/items",
                "parent": "Begining of Term",
                "order": 3,
                "icon": None,
                "parent_icon": "fas fa-box",
                "display": 1,
            },
            {
                "name": "bot_templates",
                "custom_name": "Requirement Templates",
                "description": "Create and manage reusable requirement templates for automated processes.",
                "route": "/admin/bot/templates",
                "parent": "Begining of Term",
                "order": 3,
                "icon": None,
                "parent_icon": None,
                "display": 1,
            },
            {
                "name": "bot_assignments",
                "custom_name": "Student BOT Assignments",
                "description": "Handle assignment of bot items to students.",
                "route": "/admin/bot/assignments",
                "parent": "Begining of Term",
                "order": 3,
                "icon": None,
                "parent_icon": None,
                "display": 1,
            },
            {
                "name": "bot_clearance",
                "custom_name": "BOT Clearance Portal",
                "description": "Manage student clearance processes and track clearance status.",
                "route": "/admin/bot/clearance",
                "parent": "Begining of Term",
                "order": 3,
                "icon": None,
                "parent_icon": None,
                "display": 1,
            },
            {
                'name': 'bot_warehouse',
                'custom_name': 'Warehouse',
                "description": "BOT Inventory",
                'route': '/admin/bot/warehouse',
                'parent': 'Begining of Term',
                'order': 3,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'fee_types',
                'custom_name': 'Fee Types',
                "description": "Fee Types",
                'route': '/admin/finance/fees/fee-types',
                'parent': 'Finance',
                'order': 8,
                'icon': None,
                'parent_icon': 'fas fa-wallet',
                'display': 1,
            },
            {
                'name': 'fee_structures',
                'custom_name': 'Fee Structures',
                "description": "Fee Structures",
                'route': '/admin/finance/fees/fee-structures',
                'parent': 'Finance',
                'order': 8,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'custom_fees',
                'custom_name': 'Custom Fees',
                "description": "Custom Fees",
                'route': '/admin/finance/custom-fees',
                'parent': 'Finance',
                'order': 11,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'fee_assignments',
                'custom_name': 'Fee Assignments',
                "description": "Fee Assignments",
                'route': '/admin/finance/fees/assignments',
                'parent': 'Finance',
                'order': 12,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'transport_fees',
                'custom_name': 'Transport Fees',
                "description": "Transport Fees",
                'route': '/admin/finance/transport-fees',
                'parent': 'Finance',
                'order': 13,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'payments',
                'custom_name': 'Payments',
                "description": "Payments",
                'route': '/admin/finance/payments',
                'parent': 'Finance',
                'order': 14,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'reconciliation',
                'custom_name': 'Reconciliation',
                'description': 'Manage and reconcile financial transactions and account balances.',
                'route': '/admin/finance/reconciliation',
                'parent': 'Finance',
                'order': 15,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'budgets',
                'custom_name': 'Budget',
                'description': 'Create, manage, and monitor departmental and organizational budgets.',
                'route': '/admin/finance/budgets',
                'parent': 'Finance',
                'order': 16,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'requisitions',
                'custom_name': 'Requisition',
                'description': 'Handle purchase requests, approvals, and internal requisitions.',
                'route': '/admin/finance/requisitions',
                'parent': 'Finance',
                'order': 17,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'payroll',
                'custom_name': 'Payroll',
                'description': 'Manage staff salaries, deductions, allowances, and payroll processing.',
                'route': '/admin/finance/payroll',
                'parent': 'Finance',
                'order': 18,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },
            {
                'name': 'reports',
                'custom_name': 'Reports',
                'description': 'Generate and view financial reports, summaries, and analytics.',
                'route': '/admin/finance/reports',
                'parent': 'Finance',
                'order': 19,
                'icon': None,
                'parent_icon': None,
                'display': 1,
            },

        ]
        
        # Create pages
        created_pages = {}
        for page_data in pages_to_create:
            page, created = Page.objects.get_or_create(
                name=page_data["name"],
                defaults=page_data
            )
            created_pages[page_data["name"]] = page

        self.stdout.write(self.style.SUCCESS(f'✓ Created {len(created_pages)} pages'))


        # ==================== ASSIGN PERMISSIONS TO ROLES ====================
        self.stdout.write("\n[4/5] Assigning permissions to roles...")

        # ADMIN - Gets all permissions
        for perm in created_permissions.values():
            RolePermission.objects.get_or_create(
                role=admin_role,
                permission=perm
            )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Admin: All permissions"))

        # TRANSPORT MANAGER
        transport_manager_permissions = [
            "transport_bus", "transport_drivers", "transport_driver_trip", 
            "transport_driver_bus_route", "transport_gps", "transport_onboard",
            "transport_route", "transport_tariff", "transport_type",
            "transport_book_routes", "transport_book_trips",
            "fuel_requests", "fuel_approve", "fuel_coupons", "fuel_redeem", "repair_invoice_delete",
            "repair_requests", "repair_approve", "repair_verify", "repair_invoice",
            "auth_list_drivers", "rbac_user_permissions", "rbac_user_pages"
            "bootstrap_nations", "bootstrap_relationship", "bootstrap_klass",
            "bootstrap_status", "bootstrap_setup", "bootstrap_setup", "bootstrap_status_transition",
            "bootstrap_Noneable_klass",
        ]
        for perm_name in transport_manager_permissions:
            if perm_name in created_permissions:
                RolePermission.objects.get_or_create(
                    role=transport_manager_role,
                    permission=created_permissions[perm_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Transport Manager: {len(transport_manager_permissions)} permissions"))

        # DRIVER
        driver_permissions = [
            "transport_drivers", "transport_driver_trip", "transport_gps", "fuel_redeem", "repair_invoice_delete",
            "transport_book_routes", "transport_onboard", "fuel_requests", "repair_requests", "repair_invoice",
            "rbac_user_permissions", "rbac_user_pages"
        ]
        for perm_name in driver_permissions:
            if perm_name in created_permissions:
                RolePermission.objects.get_or_create(
                    role=driver_role,
                    permission=created_permissions[perm_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Driver: {len(driver_permissions)} permissions"))

        # TEACHER
        teacher_permissions = [
            "enrollment_admission_list", 
            "enrollment_get_application", "enrollment_admitted_students",
            "enrollment_student_by_admission", "enrollment_emergency_by_admission",
            "enrollment_guardian_by_admission", "enrollment_interview_by_admission",
            "enrollment_remarks", "enrollment_remark_by_admission",
            "enrollment_uploads_by_admission", "enrollment_submit",
            "rbac_user_permissions", "rbac_user_pages"
        ]
        for perm_name in teacher_permissions:
            if perm_name in created_permissions:
                RolePermission.objects.get_or_create(
                    role=teacher_role,
                    permission=created_permissions[perm_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Teacher: {len(teacher_permissions)} permissions"))

        # STUDENT
        student_permissions = [
            "enrollment_my_admissions", "enrollment_get_application",
            "enrollment_admission_list", "enrollment_student",
            "transport_book", "transport_my_bookings", "transport_book_routes",
            "transport_book_trips", "rbac_user_permissions", "rbac_user_pages",
            "bootstrap_nations", "bootstrap_relationship", "bootstrap_klass",
            "bootstrap_status", "bootstrap_setup", "transport_type",
            "bootstrap_Noneable_klass", "rbac_user_permissions", "rbac_user_pages",
        ]
        for perm_name in student_permissions:
            if perm_name in created_permissions:
                RolePermission.objects.get_or_create(
                    role=student_role,
                    permission=created_permissions[perm_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Student: {len(student_permissions)} permissions"))

        # APPLICANT
        applicant_permissions = [
            "enrollment_emergency", "enrollment_guardian", "enrollment_interview",
            "enrollment_student", "enrollment_my_admissions", "enrollment_get_application",
            "enrollment_student_by_admission", "enrollment_emergency_by_admission",
            "enrollment_guardian_by_admission", "enrollment_interview_by_admission",
            "enrollment_remark_by_admission", "enrollment_uploads_by_admission",
            "enrollment_delete_upload", "enrollment_submit", "enrollment_uploads", 
            "enrollment_adm_package", "enrollment_admission_list", "enrollment_admitted_students",
            "transport_my_bookings", "transport_book_routes",
            "bootstrap_nations", "bootstrap_relationship", "bootstrap_klass",
            "bootstrap_status", "bootstrap_setup", 
            "bootstrap_Noneable_klass", "rbac_user_permissions", "rbac_user_pages",
        ]
        for perm_name in applicant_permissions:
            if perm_name in created_permissions:
                RolePermission.objects.get_or_create(
                    role=applicant_role,
                    permission=created_permissions[perm_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Applicant: {len(applicant_permissions)} permissions"))

        # PARENT/GUARDIAN
        # parent_permissions = [
        #     "enrollment_my_admissions", "enrollment_get_application",
        #     "transport_my_bookings", "transport_book_routes", "enrollment_admission_list",
        #     "bootstrap_nations", "bootstrap_relationship", "bootstrap_klass",
        #     "bootstrap_status", "bootstrap_setup", 
        #     "bootstrap_Noneable_klass", "rbac_user_permissions", "rbac_user_pages",
        # ]
        # for perm_name in parent_permissions:
        #     if perm_name in created_permissions:
        #         RolePermission.objects.get_or_create(
        #             role=parent_role,
        #             permission=created_permissions[perm_name]
        #         )
        # self.stdout.write(self.style.SUCCESS(f"  ✓ Parent/Guardian: {len(parent_permissions)} permissions"))

        # ACCOUNTANT
        accountant_permissions = [
            "fuel_requests", "fuel_approve", "fuel_coupons",
            "repair_requests", "repair_approve", "repair_verify", "repair_invoice",
            "bootstrap_nations", "bootstrap_relationship", "bootstrap_klass",
            "bootstrap_status", "bootstrap_setup", 
            "bootstrap_Noneable_klass", "rbac_user_permissions", "rbac_user_pages",
        ]
        for perm_name in accountant_permissions:
            if perm_name in created_permissions:
                RolePermission.objects.get_or_create(
                    role=accountant_role,
                    permission=created_permissions[perm_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Accountant: {len(accountant_permissions)} permissions"))


        # ==================== ASSIGN PAGES TO ROLES ====================
        self.stdout.write("\n[5/5] Assigning pages to roles...")
        # add finance
       # ADMIN - pending, admitted, online_admissions
        admin_pages = [
            "draft", "pending", "verified", "approved", "admitted", "rejected",
            "users", "roles", "pages", "permissions", "userRoles", "rolePermissions",
            "rolePages", "bot_items", "bot_templates", "bot_assignments", "bot_clearance",
            "bot_warehouse"
        ]
        for page_name in admin_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=admin_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Admin: {len(admin_pages)} pages"))

        # TRANSPORT MANAGER - Overlapping access with Admin on transport, fuel, and maintenance
        transport_manager_pages = [
            "bus_tracking", "buses", "drivers", "routes", 
            "driver_bus_routes", "transport_types", "transport_tariffs",
            "coupons", "fuel_requests_L1", "fuel_requests_L2",
            "all_fuel_requests", "pending_maintenance_requests",
            "all_maintenance_requests"
        ]
        for page_name in transport_manager_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=transport_manager_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Transport Manager: {len(transport_manager_pages)} pages"))

        # DRIVER
        driver_pages = ["my_fuel_requests", "my_maintenance_requests"]
        for page_name in driver_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=driver_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Driver: {len(driver_pages)} pages"))

        # TEACHER
        # teacher_pages = [
        #     "online_admissions", "draft", "pending", "verified", 
        #     "approved", "admitted", "rejected"
        # ]
        # for page_name in teacher_pages:
        #     if page_name in created_pages:
        #         RolePage.objects.get_or_create(
        #             role=teacher_role,
        #             page=created_pages[page_name]
        #         )
        # self.stdout.write(self.style.SUCCESS(f"  ✓ Teacher: {len(teacher_pages)} pages"))

        # STUDENT
        student_pages = ["my_applications", "my_transport", "form", "bot_clearance"]
        for page_name in student_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=student_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Student: {len(student_pages)} pages"))

        # APPLICANT
        applicant_pages = ["my_applications", "form"]
        for page_name in applicant_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=applicant_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Applicant: {len(applicant_pages)} pages"))

        # PARENT/GUARDIAN
        parent_pages = ["my_applications", "form", "bot_clearance"]
        for page_name in applicant_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=parent_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Applicant: {len(parent_pages)} pages"))

        # ACCOUNTANT - Overlapping access with Admin on fuel and maintenance
        accountant_pages = [
            "transport", "coupons", "fuel_requests_L1", "fuel_requests_L2", 
            "all_fuel_requests", "pending_maintenance_requests", "all_maintenance_requests",
            "fee_types", "fee_structures", "custom_fees", "fee_assignments", "transport_fees",
            "payments", "reconciliation", "budgets", "requisitions", "payroll", "reports"
        ]
        for page_name in accountant_pages:
            if page_name in created_pages:
                RolePage.objects.get_or_create(
                    role=accountant_role,
                    page=created_pages[page_name]
                )
        self.stdout.write(self.style.SUCCESS(f"  ✓ Accountant: {len(accountant_pages)} pages"))

        self.stdout.write("\n" + "="*60)
        self.stdout.write(self.style.SUCCESS("✅ RBAC setup complete!"))
        self.stdout.write("="*60)
        self.stdout.write(f"\nSummary:")
        self.stdout.write(f"  • Roles: 8")
        self.stdout.write(f"  • Permissions: {len(permissions_data)}")
        self.stdout.write(f"  • Pages: {len(created_pages)}")
        self.stdout.write(f"\nKey Features:")
        self.stdout.write(f"  • All pages: block=0, open=0")
        self.stdout.write(f"  • Bootstrap endpoints: open to all users (open=1)")
        self.stdout.write(f"  • RBAC endpoints: Admin only")
        self.stdout.write(f"  • /auth/list/admin: Admin only")
        self.stdout.write(f"  • Fuel & Maintenance: Accessible by Admin, Transport Manager, and Accountant")
        self.stdout.write(f"  • /enrollment/admission: Accessible by Applicant and Student")
        self.stdout.write(f"  • /enrollment/student?status=DRAFT: Filter handled in backend for Admin only")
        self.stdout.write(f"\nNext steps:")
        self.stdout.write(f"  1. Assign roles to users via: /rbac/users/assign-role")
        self.stdout.write(f"  2. Implement backend filtering for /enrollment/student by status")
        self.stdout.write(f"  3. Test middleware with different user roles")
        self.stdout.write(f"  4. Add Finance and BOT modules when ready\n")