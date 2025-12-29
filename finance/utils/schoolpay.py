"""
SchoolPay Payment Gateway API Client

This module provides integration with SchoolPay's API for student registration,
transaction synchronization, and payment initiation.

Features:
- Student registration to SchoolPay
- Transaction sync (single date and date range)
- Payment initiation for mobile money
- MD5 hash authentication
"""

import hashlib
import re
from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional

import requests
from django.conf import settings


class SchoolPayError(Exception):
    """Custom exception for SchoolPay API errors"""
    pass


class SchoolPayAPI:
    """
    SchoolPay Payment Gateway API Client

    Handles all interactions with the SchoolPay payment gateway including
    student registration, transaction sync, and payment initiation.
    """

    def __init__(self):
        """Initialize SchoolPay API client with configuration from settings"""
        self.school_code = getattr(settings, 'SCHOOLPAY_SCHOOL_CODE', '')
        self.password = getattr(settings, 'SCHOOLPAY_PASSWORD', '')

        # Get base URL from settings (defaults to test URL)
        self.base_url = getattr(settings, 'SCHOOLPAY_BASE_URL',
                                'https://schoolpaytest.servicecops.com/uatpaymentapi/AndroidRS')

    def _generate_md5_hash(self, *params):
        """
        Generate MD5 hash for API authentication.

        Args:
            *params: Parameters to concatenate and hash

        Returns:
            str: MD5 hash in uppercase
        """
        concatenated = ''.join(str(p) for p in params)
        return hashlib.md5(concatenated.encode()).hexdigest().upper()

    def _extract_term_number(self, term_name: str) -> str:
        """
        Extract term number from term name.

        Args:
            term_name: Term name (e.g., "Term 1", "Term 2", "First Term")

        Returns:
            str: Term number ("1", "2", or "3")
        """
        if not term_name:
            return '1'  # Default to Term 1

        term_lower = term_name.lower()

        # Try to find digit first
        digit_match = re.search(r'\d', term_name)
        if digit_match:
            return digit_match.group()

        # Check for word forms
        if 'first' in term_lower or 'one' in term_lower:
            return '1'
        elif 'second' in term_lower or 'two' in term_lower:
            return '2'
        elif 'third' in term_lower or 'three' in term_lower:
            return '3'

        return '1'  # Default fallback

    def _generate_registration_number(self, student) -> str:
        """
        Generate registration number in format: HPS/TM{term}/{year}/{id}

        Examples:
            - Term 1, 2025, student 1 → "HPS/TM1/25/0001"
            - Term 2, 2025, student 42 → "HPS/TM2/25/0042"
            - Term 3, 2025, student 100 → "HPS/TM3/25/0100"

        Args:
            student: Student model instance

        Returns:
            str: Formatted registration number
        """
        # Extract term number from current_term
        term_number = '1'  # Default
        if student.current_term:
            term_number = self._extract_term_number(student.current_term.name)

        # Get year from current_acadyr (e.g., "2025/2026" → "25")
        year = '25'  # Default
        if student.current_acadyr:
            year = student.current_acadyr.split('/')[0][-2:]

        # Format: HPS/TM{term}/YY/{student_id}
        return f"HPS/TM{term_number}/{year}/{student.id:04d}"

    def register_student(self, student) -> Dict:
        """
        Register student to SchoolPay and get payment code.

        Args:
            student: Student model instance

        Returns:
            Dict containing:
                - paymentCode: SchoolPay generated student payment code (SPC)
                - studentName: Registered student name
                - returnCode: 0 for success
                - returnMessage: Status message

        Raises:
            SchoolPayError: If registration fails
        """
        # Use application_code as external student code
        if not hasattr(student, 'admission_id') or not student.admission_id:
            raise SchoolPayError("Student must have an associated admission with application_code")

        external_student_code = student.admission_id.application_code

        # Generate registration number
        registration_number = self._generate_registration_number(student)

        # Generate request hash: MD5(schoolCode + externalStudentCode + password)
        request_hash = self._generate_md5_hash(
            self.school_code,
            external_student_code,
            self.password
        )

        # Build URL
        url = f"{self.base_url}/SyncSchoolStudent/{self.school_code}/{external_student_code}/{request_hash}"

        # Extract guardian phone from admission if available
        guardian_phone = ""
        if hasattr(student, 'admission_id') and student.admission_id:
            # Try to get phone from user profile
            if hasattr(student.admission_id.user, 'phone'):
                guardian_phone = student.admission_id.user.phone or ""

        # Build payload matching SchoolPay API format
        payload = {
            "firstName": student.first_name,
            "middleName": "",  # Can be added if available in student model
            "lastName": student.last_name,
            "classCode": student.class_applied.name if student.class_applied else "",
            "guardianPhone": guardian_phone,
            "gender": student.gender[0] if student.gender else "M",  # "M" or "F"
            "dateOfBirth": str(student.dob) if student.dob else "",
            "registrationNumber": registration_number
        }

        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()

            data = response.json()

            # Check for errors
            if data.get('returnCode') != 0:
                error_msg = data.get('returnMessage', 'Unknown error')
                raise SchoolPayError(f"SchoolPay registration failed: {error_msg} (Code: {data.get('returnCode')})")

            return {
                'paymentCode': data.get('paymentCode'),
                'studentName': data.get('studentName'),
                'returnCode': data.get('returnCode'),
                'returnMessage': data.get('returnMessage')
            }

        except requests.exceptions.RequestException as e:
            raise SchoolPayError(f"Failed to register student to SchoolPay: {str(e)}")

    def sync_transactions_by_date(self, transaction_date: str) -> Dict:
        """
        Sync transactions for a specific date.

        Args:
            transaction_date: Date in format "YYYY-MM-DD"

        Returns:
            Dict containing:
                - returnCode: 0 for success
                - transactions: List of transaction dictionaries

        Raises:
            SchoolPayError: If sync fails
        """
        # Date format: yyyy-MM-dd (keep hyphens as per API documentation)
        date_formatted = transaction_date

        # Generate request hash: MD5(schoolCode + date + password)
        request_hash = self._generate_md5_hash(
            self.school_code,
            date_formatted,
            self.password
        )

        # Build URL
        url = f"{self.base_url}/SyncSchoolTransactions/{self.school_code}/{date_formatted}/{request_hash}"

        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()

            data = response.json()

            # Check for errors
            if data.get('returnCode') != 0:
                error_msg = data.get('returnMessage', 'Unknown error')
                raise SchoolPayError(f"Transaction sync failed: {error_msg} (Code: {data.get('returnCode')})")

            return {
                'returnCode': data.get('returnCode'),
                'returnMessage': data.get('returnMessage'),
                'transactions': data.get('returnObject', [])
            }

        except requests.exceptions.RequestException as e:
            raise SchoolPayError(f"Failed to sync transactions: {str(e)}")

    def sync_transactions_by_date_range(self, from_date: str, to_date: str) -> Dict:
        """
        Sync transactions for a date range.

        Args:
            from_date: Start date in format "YYYY-MM-DD"
            to_date: End date in format "YYYY-MM-DD"

        Returns:
            Dict containing:
                - returnCode: 0 for success
                - transactions: List of transaction dictionaries

        Raises:
            SchoolPayError: If sync fails
        """
        # Date format: yyyy-MM-dd (keep hyphens as per API documentation)
        from_date_formatted = from_date
        to_date_formatted = to_date

        # Generate request hash: MD5(schoolCode + fromDate + toDate + password)
        request_hash = self._generate_md5_hash(
            self.school_code,
            from_date_formatted,
            to_date_formatted,
            self.password
        )

        # Build URL
        url = f"{self.base_url}/SchoolRangeTransactions/{self.school_code}/{from_date_formatted}/{to_date_formatted}/{request_hash}"

        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()

            data = response.json()

            # Check for errors
            if data.get('returnCode') != 0:
                error_msg = data.get('returnMessage', 'Unknown error')
                raise SchoolPayError(f"Transaction sync failed: {error_msg} (Code: {data.get('returnCode')})")

            return {
                'returnCode': data.get('returnCode'),
                'returnMessage': data.get('returnMessage'),
                'transactions': data.get('returnObject', [])
            }

        except requests.exceptions.RequestException as e:
            raise SchoolPayError(f"Failed to sync transactions: {str(e)}")

    def initiate_mobile_payment(
        self,
        student_payment_code: str,
        amount: Decimal,
        phone_number: str,
        channel_code: str = 'MTN_UG'
    ) -> Dict:
        """
        Initiate mobile money payment (sends prompt to phone).

        Args:
            student_payment_code: SchoolPay payment code (SPC)
            amount: Amount to charge
            phone_number: Phone number in format "0774008833"
            channel_code: "MTN_UG" or "AIRTEL_UG"

        Returns:
            Dict containing:
                - returnCode: 0 for success
                - returnMessage: Status message
                - returnObject: Transaction details

        Raises:
            SchoolPayError: If payment initiation fails
        """
        url = f"{self.base_url}/RequestSchoolpayPaymentForChannel"

        # API expects form-encoded data, not JSON
        # Note: Payment initiation doesn't require hash authentication
        payload = {
            "channelCode": channel_code,
            "phoneNumber": phone_number,
            "studentReference": student_payment_code,
            "amount": str(int(amount))
        }

        headers = {
            'Accept': 'application/json'
        }

        try:
            # Send as form data (application/x-www-form-urlencoded)
            response = requests.post(url, data=payload, headers=headers, timeout=30)
            response.raise_for_status()

            data = response.json()

            # Check for errors
            if data.get('returnCode') != 0:
                error_msg = data.get('returnMessage', 'Unknown error')
                raise SchoolPayError(f"Payment initiation failed: {error_msg} (Code: {data.get('returnCode')})")

            return {
                'returnCode': data.get('returnCode'),
                'returnMessage': data.get('returnMessage'),
                'returnObject': data.get('returnObject')
            }

        except requests.exceptions.RequestException as e:
            raise SchoolPayError(f"Failed to initiate payment: {str(e)}")


# Singleton instance for easy import
schoolpay_api = SchoolPayAPI()
