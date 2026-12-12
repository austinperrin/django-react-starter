"""Models owned by the identity domain."""

from .factor_failure import FactorFailure
from .password_failure import PasswordFailure
from .recovery_code import RecoveryCode
from .recovery_failure import RecoveryFailure
from .registration_request import RegistrationRequest
from .role import Role
from .role_assignment import RoleAssignment
from .security_event import SecurityEvent
from .user import User
from .used_authentication_proof import UsedAuthenticationProof

__all__ = [
    'FactorFailure', 'PasswordFailure', 'RecoveryCode', 'RecoveryFailure',
    'RegistrationRequest', 'Role', 'RoleAssignment', 'SecurityEvent', 'User', 'UsedAuthenticationProof',
]
