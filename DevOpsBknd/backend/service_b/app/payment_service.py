from enum import Enum
from typing import Dict, Set
from .models import PaymentStatusEnum


class PaymentStateMachine:
    """
    Implements state machine logic for payment transitions.
    Defines allowed state transitions for payments.
    """
    
    ALLOWED_TRANSITIONS: Dict[PaymentStatusEnum, Set[PaymentStatusEnum]] = {
        PaymentStatusEnum.INITIATED: {PaymentStatusEnum.PENDING},
        PaymentStatusEnum.PENDING: {PaymentStatusEnum.SUCCESS, PaymentStatusEnum.FAILED},
        PaymentStatusEnum.SUCCESS: set(),  # No further transitions from SUCCESS
        PaymentStatusEnum.FAILED: set(),   # No further transitions from FAILED
    }

    @classmethod
    def is_valid_transition(cls, current_status: PaymentStatusEnum, new_status: PaymentStatusEnum) -> bool:
        """
        Check if a transition from current_status to new_status is allowed.
        
        Args:
            current_status: The current status of the payment
            new_status: The new status to transition to
            
        Returns:
            True if the transition is allowed, False otherwise
        """
        allowed_new_statuses = cls.ALLOWED_TRANSITIONS.get(current_status, set())
        return new_status in allowed_new_statuses

    @classmethod
    def get_allowed_transitions(cls, current_status: PaymentStatusEnum) -> Set[PaymentStatusEnum]:
        """
        Get all allowed transitions from a given status.
        
        Args:
            current_status: The current status of the payment
            
        Returns:
            Set of allowed next statuses
        """
        return cls.ALLOWED_TRANSITIONS.get(current_status, set())


def validate_status_transition(current_status: PaymentStatusEnum, new_status: PaymentStatusEnum) -> bool:
    """
    Convenience function to validate if a status transition is allowed.
    
    Args:
        current_status: Current status of the payment
        new_status: New status to transition to
        
    Returns:
        True if transition is valid, raises exception if not
    """
    if not PaymentStateMachine.is_valid_transition(current_status, new_status):
        allowed = PaymentStateMachine.get_allowed_transitions(current_status)
        raise ValueError(
            f"Invalid status transition from {current_status} to {new_status}. "
            f"Allowed transitions: {list(allowed)}"
        )
    return True