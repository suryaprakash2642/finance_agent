"""
Blackboard Exceptions (bb.v1)

Custom exceptions for blackboard system violations.
"""


class BlackboardException(Exception):
    """Base exception for all blackboard-related errors"""
    pass


class ACLViolation(BlackboardException):
    """
    Raised when a write operation violates ACL rules.
    
    Per locked specification: Facts only from deterministic_engine;
    Final only from judge; etc.
    """
    pass


class ReferentialIntegrityError(BlackboardException):
    """
    Raised when referential integrity checks fail.
    
    Example: Hypothesis references non-existent fact_id
    """
    pass


class VersioningError(BlackboardException):
    """
    Raised when versioning rules are violated.
    
    Example: Attempting to modify immutable envelope
    """
    pass
