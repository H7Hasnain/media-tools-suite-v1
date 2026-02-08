"""
Email Verifier - Verify email addresses and extract information.
"""
import re
import dns.resolver
import smtplib
import socket
from typing import Dict

class EmailVerifier:
    def __init__(self):
        self.email_regex = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
    
    def verify_email(self, email: str, check_smtp: bool = False) -> Dict:
        """
        Verify an email address.
        
        Args:
            email: Email address to verify
            check_smtp: Whether to check SMTP server (slower but more accurate)
            
        Returns:
            Dictionary with verification results
        """
        try:
            result = {
                'email': email,
                'valid_format': False,
                'domain_exists': False,
                'mx_records': [],
                'smtp_check': None,
                'disposable': False,
                'free_provider': False,
            }
            
            # Check format
            if not self.email_regex.match(email):
                return {
                    'status': 'invalid',
                    'error': 'Invalid email format',
                    **result
                }
            
            result['valid_format'] = True
            
            # Extract domain
            domain = email.split('@')[1]
            
            # Check if domain exists and has MX records
            try:
                mx_records = dns.resolver.resolve(domain, 'MX')
                result['domain_exists'] = True
                result['mx_records'] = [str(mx.exchange) for mx in mx_records]
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers):
                return {
                    'status': 'invalid',
                    'error': 'Domain does not exist or has no MX records',
                    **result
                }
            
            # Check if disposable email
            result['disposable'] = self._is_disposable(domain)
            
            # Check if free provider
            result['free_provider'] = self._is_free_provider(domain)
            
            # SMTP check (optional, can be slow)
            if check_smtp and result['mx_records']:
                result['smtp_check'] = self._check_smtp(email, result['mx_records'][0])
            
            return {
                'status': 'valid',
                **result
            }
            
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e),
                'email': email
            }
    
    def verify_bulk(self, emails: list, check_smtp: bool = False) -> Dict:
        """
        Verify multiple email addresses.
        
        Args:
            emails: List of email addresses
            check_smtp: Whether to check SMTP server
            
        Returns:
            Dictionary with bulk verification results
        """
        results = []
        for email in emails:
            results.append(self.verify_email(email, check_smtp))
        
        valid_count = sum(1 for r in results if r.get('status') == 'valid')
        
        return {
            'status': 'success',
            'total': len(emails),
            'valid': valid_count,
            'invalid': len(emails) - valid_count,
            'results': results
        }
    
    def _is_disposable(self, domain: str) -> bool:
        """Check if domain is a disposable email provider."""
        disposable_domains = [
            'tempmail.com', 'guerrillamail.com', '10minutemail.com',
            'mailinator.com', 'throwaway.email', 'temp-mail.org',
            'fakeinbox.com', 'trashmail.com', 'maildrop.cc'
        ]
        return domain.lower() in disposable_domains
    
    def _is_free_provider(self, domain: str) -> bool:
        """Check if domain is a free email provider."""
        free_providers = [
            'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com',
            'aol.com', 'icloud.com', 'mail.com', 'protonmail.com',
            'zoho.com', 'yandex.com'
        ]
        return domain.lower() in free_providers
    
    def _check_smtp(self, email: str, mx_host: str) -> Dict:
        """Check if email exists via SMTP."""
        try:
            # Remove trailing dot from MX host
            mx_host = str(mx_host).rstrip('.')
            
            # Connect to SMTP server
            server = smtplib.SMTP(timeout=10)
            server.connect(mx_host)
            server.helo(server.local_hostname)
            server.mail('verify@example.com')
            code, message = server.rcpt(email)
            server.quit()
            
            return {
                'exists': code == 250,
                'code': code,
                'message': message.decode() if isinstance(message, bytes) else str(message)
            }
            
        except Exception as e:
            return {
                'exists': None,
                'error': str(e)
            }

def verify_email(email: str, check_smtp: bool = False) -> Dict:
    """Convenience function to verify single email."""
    verifier = EmailVerifier()
    return verifier.verify_email(email, check_smtp)

def verify_emails_bulk(emails: list, check_smtp: bool = False) -> Dict:
    """Convenience function to verify multiple emails."""
    verifier = EmailVerifier()
    return verifier.verify_bulk(emails, check_smtp)
