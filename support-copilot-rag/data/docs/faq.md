# Support FAQ

## Password reset
If a user cannot reset password, ask them to:
1. Use the "Forgot password" link.
2. Check spam folder for reset email.
3. Wait 10 minutes and request a new link.

Escalate to a human agent if reset email still does not arrive after 3 attempts.

## Refund policy
Standard subscription refunds are possible within 14 days after payment if usage is below 2 hours.
Enterprise contracts are non-refundable unless stated otherwise in contract terms.

## API errors
If API responds with 401, verify token expiration and scope.
If API responds with 429, reduce request rate and retry with exponential backoff.
