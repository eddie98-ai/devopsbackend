"""Initial migration for Payment model

Revision ID: 0001
Revises: 
Create Date: 2023-11-22 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM
import datetime


# revision identifiers, used by Alembic.
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create currency enum
    currency_enum = ENUM("UGX", "USD", name="currency_enum", create_type=False)
    currency_enum.create(op.get_bind(), checkfirst=True)
    
    # Create payment_method enum
    payment_method_enum = ENUM("MOBILE_MONEY", name="payment_method_enum", create_type=False)
    payment_method_enum.create(op.get_bind(), checkfirst=True)
    
    # Create payment_status enum
    payment_status_enum = ENUM("INITIATED", "PENDING", "SUCCESS", "FAILED", name="payment_status_enum", create_type=False)
    payment_status_enum.create(op.get_bind(), checkfirst=True)

    # Create payments table
    op.create_table('payments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('reference', sa.String(), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('currency', currency_enum, nullable=False),
        sa.Column('payment_method', payment_method_enum, nullable=False),
        sa.Column('customer_phone', sa.String(), nullable=False),
        sa.Column('customer_email', sa.String(), nullable=False),
        sa.Column('status', payment_status_enum, nullable=False),
        sa.Column('provider_transaction_id', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('reference')
    )

    # Create indexes
    op.create_index(op.f('ix_payments_id'), 'payments', ['id'], unique=False)
    op.create_index(op.f('ix_payments_reference'), 'payments', ['reference'], unique=True)


def downgrade() -> None:
    # Drop indexes
    op.drop_index(op.f('ix_payments_reference'), table_name='payments')
    op.drop_index(op.f('ix_payments_id'), table_name='payments')
    
    # Drop table
    op.drop_table('payments')
    
    # Drop enums
    op.execute("DROP TYPE IF EXISTS currency_enum;")
    op.execute("DROP TYPE IF EXISTS payment_method_enum;")
    op.execute("DROP TYPE IF EXISTS payment_status_enum;")