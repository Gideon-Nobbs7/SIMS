"""
PesaPal Payment Gateway API Client

This module provides a complete integration with PesaPal's v3 API for processing
online payments. It handles authentication, order submission, transaction status
queries, and IPN (Instant Payment Notification) registration.

Features:
- OAuth token management with caching
- Order submission to PesaPal
- Transaction status queries
- IPN registration for webhooks
- Comprehensive error handling
"""

import time
from decimal import Decimal
from typing import Dict, Optional

import requests
from django.conf import settings
from django.core.cache import cache


class PesapalError(Exception):
    """Custom exception for PesaPal API errors"""
    pass


class PesapalAPI:
    """
    PesaPal Payment Gateway API Client
    
    Handles all interactions with the PesaPal payment gateway including
    authentication, order submission, and transaction status queries.
    """
    
    def __init__(self):
        """Initialize PesaPal API client with configuration from settings"""
        self.environment = settings.PESAPAL_ENVIRONMENT
        self.consumer_key = settings.PESAPAL_CONSUMER_KEY
        self.consumer_secret = settings.PESAPAL_CONSUMER_SECRET
        self.base_url = settings.PESAPAL_BASE_URL
        self.ipn_url = settings.PESAPAL_IPN_URL
        self.callback_url = settings.PESAPAL_CALLBACK_URL
        self.notification_id = settings.PESAPAL_NOTIFICATION_ID        
        # Token cache settings (PesaPal tokens expire after 5 minutes)
        self.token_cache_key = 'pesapal_access_token'
        self.token_cache_timeout = settings.PESAPAL_TOKEN_CACHE_TIMEOUT
        
        # Validate required configuration
        # if not self.consumer_key or not self.consumer_secret:
        #     raise PesapalError(
        #         "PesaPal credentials not configured. "
        #         "Please set PESAPAL_CONSUMER_KEY and PESAPAL_CONSUMER_SECRET in .env file."
        #     )
        
        # if not self.base_url:
        #     raise PesapalError(
        #         "PESAPAL_BASE_URL not configured. "
        #         "This should be automatically set based on PESAPAL_ENVIRONMENT."
        #     )
    
    def get_token(self, force_refresh: bool = False) -> str:
        """
        Get OAuth bearer token from PesaPal with caching.
        
        Tokens are cached to minimize API calls. PesaPal tokens expire after 5 minutes,
        so we cache for 4 minutes to ensure validity.
        
        Args:
            force_refresh: Force token refresh even if cached token exists
        
        Returns:
            str: Bearer token for API authentication
        
        Raises:
            PesapalError: If token retrieval fails
        """
        # Check cache first unless forced refresh
        if not force_refresh:
            cached_token = cache.get(self.token_cache_key)
            if cached_token:
                return cached_token
        
        # Request new token from PesaPal
        url = f"{self.base_url}/Auth/RequestToken"
        
        payload = {
            "consumer_key": self.consumer_key,
            "consumer_secret": self.consumer_secret
        }
        
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if 'token' not in data:
                raise PesapalError(f"Token not found in response: {data}")
            
            token = data['token']
            
            # Cache the token for future requests
            cache.set(self.token_cache_key, token, self.token_cache_timeout)
            
            return token
            
        except requests.exceptions.RequestException as e:
            raise PesapalError(f"Failed to get PesaPal token: {str(e)}")
        except (KeyError, ValueError) as e:
            raise PesapalError(f"Invalid token response format: {str(e)}")
    
    def submit_order(
        self,
        payment_code: str,
        amount: Decimal,
        description: str,
        billing_address: Dict,
        payment_method: str = ''
    ) -> Dict:
        """
        Submit payment order to PesaPal.
        
        Creates a payment order and returns a redirect URL for the user to complete
        payment on PesaPal's secure payment page.
        
        Args:
            payment_code: Student Payment Code (SPC) or Transport Payment Code (TPC)
            amount: Payment amount in UGX
            description: Payment description (e.g., "Term 1 School Fees")
            billing_address: Dict with email_address, phone_number, first_name, last_name
            payment_method: Optional specific payment method (e.g., "Mpesa")
        
        Returns:
            Dict containing:
                - order_tracking_id: PesaPal's tracking ID
                - merchant_reference: Our unique reference
                - redirect_url: PesaPal payment page URL
                - status: Order status
        
        Raises:
            PesapalError: If order submission fails
        """
        token = self.get_token()
        
        url = f"{self.base_url}/Transactions/SubmitOrderRequest"
        
        headers = {
            "Authorization": f"Bearer {token}",
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        # Generate unique merchant reference
        # Format: [PAYMENT_CODE]-[TIMESTAMP]
        timestamp = str(int(time.time()))
        merchant_reference = f"{payment_code}-{timestamp}"
        
        # Ensure notification_id is set
        if not self.notification_id:
            raise PesapalError(
                "PESAPAL_NOTIFICATION_ID not configured. "
                "Please register IPN first using POST /finance/payments/pesapal/register-ipn"
            )
        
        # Build payload
        payload = {
            "id": merchant_reference,
            "currency": "UGX",
            "amount": float(amount),
            "description": description,
            "callback_url": self.callback_url,
            "notification_id": self.notification_id,
            "billing_address": billing_address
        }
        
        # Add payment method if specified
        if payment_method:
            payload["payment_method"] = payment_method
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            # PesaPal response format:
            # {
            #   "order_tracking_id": "...",
            #   "merchant_reference": "...",
            #   "redirect_url": "...",
            #   "error": {...},
            #   "status": "200"
            # }
            
            if data.get('error') or data.get('status') != '200':
                error_msg = data.get('error', {}).get('message', 'Unknown error')
                raise PesapalError(f"PesaPal order submission failed: {error_msg}")
            
            return {
                'order_tracking_id': data.get('order_tracking_id'),
                'merchant_reference': data.get('merchant_reference'),
                'redirect_url': data.get('redirect_url'),
                'status': data.get('status')
            }
            
        except requests.exceptions.RequestException as e:
            raise PesapalError(f"Failed to submit order to PesaPal: {str(e)}")
    
    def get_transaction_status(self, order_tracking_id: str) -> Dict:
        """
        Query transaction status from PesaPal.
        
        Used to verify payment status when processing IPN webhooks or for
        manual verification.
        
        Args:
            order_tracking_id: PesaPal's order tracking ID
        
        Returns:
            Dict containing transaction details including:
                - payment_method: Payment method used
                - amount: Payment amount
                - payment_status_description: Human-readable status
                - payment_status_code: Numeric status code
                - merchant_reference: Our reference
                - confirmation_code: Payment confirmation code
                - etc.
        
        Raises:
            PesapalError: If query fails
        """
        token = self.get_token()
        
        url = f"{self.base_url}/Transactions/GetTransactionStatus"
        
        headers = {
            "Authorization": f"Bearer {token}",
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        params = {
            "orderTrackingId": order_tracking_id
        }
        
        try:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            return {
                'payment_method': data.get('payment_method'),
                'amount': data.get('amount'),
                'created_date': data.get('created_date'),
                'confirmation_code': data.get('confirmation_code'),
                'payment_status_description': data.get('payment_status_description'),
                'description': data.get('description'),
                'message': data.get('message'),
                'payment_account': data.get('payment_account'),
                'call_back_url': data.get('call_back_url'),
                'status_code': data.get('status_code'),
                'merchant_reference': data.get('merchant_reference'),
                'payment_status_code': data.get('payment_status_code'),
                'currency': data.get('currency'),
                'error': data.get('error'),
                'status': data.get('status')
            }
            
        except requests.exceptions.RequestException as e:
            raise PesapalError(f"Failed to query transaction status: {str(e)}")
    
    def register_ipn(self, ipn_url: Optional[str] = None) -> Dict:
        """
        Register IPN (Instant Payment Notification) URL with PesaPal.
        
        This should be called once during initial setup. The returned ipn_id
        must be saved to PESAPAL_NOTIFICATION_ID in .env file.
        
        Args:
            ipn_url: IPN URL (defaults to settings.PESAPAL_IPN_URL if not provided)
        
        Returns:
            Dict containing:
                - url: Registered IPN URL
                - ipn_id: Notification ID (save this to PESAPAL_NOTIFICATION_ID)
                - created_date: Registration timestamp
                - ipn_notification_type: Notification type (POST)
                - ipn_status: Registration status
        
        Raises:
            PesapalError: If registration fails
        """
        token = self.get_token()
        
        url = f"{self.base_url}/URLSetup/RegisterIPN"
        
        headers = {
            "Authorization": f"Bearer {token}",
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        payload = {
            "url": ipn_url or self.ipn_url,
            "ipn_notification_type": "POST"
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            return {
                'url': data.get('url'),
                'ipn_id': data.get('ipn_id'),
                'created_date': data.get('created_date'),
                'ipn_notification_type': data.get('ipn_notification_type'),
                'ipn_status': data.get('ipn_status'),
                'error': data.get('error'),
                'status': data.get('status')
            }
            
        except requests.exceptions.RequestException as e:
            raise PesapalError(f"Failed to register IPN: {str(e)}")


# Singleton instance for easy import
pesapal_api = PesapalAPI()
