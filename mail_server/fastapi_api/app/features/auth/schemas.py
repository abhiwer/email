from pydantic import BaseModel


class RegisterPayload(BaseModel):
    email: str
    password: str


class LoginPayload(BaseModel):
    email: str
    password: str
    mfa_code: str | None = None


class LoginResponse(BaseModel):
    token: str


class PasswordResetRequestPayload(BaseModel):
    email: str


class PasswordResetRequestResponse(BaseModel):
    reset_token: str | None = None


class PasswordResetConfirmPayload(BaseModel):
    token: str
    new_password: str


class EmailVerificationRequestPayload(BaseModel):
    email: str


class EmailVerificationRequestResponse(BaseModel):
    verification_token: str | None = None


class EmailVerificationConfirmPayload(BaseModel):
    token: str


class MfaSetupResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaVerifyPayload(BaseModel):
    code: str


class WebAuthnOptionsResponse(BaseModel):
    options: dict


class WebAuthnRegisterVerifyPayload(BaseModel):
    credential: dict


class WebAuthnLoginOptionsPayload(BaseModel):
    email: str
    password: str


class WebAuthnLoginVerifyPayload(BaseModel):
    email: str
    credential: dict
