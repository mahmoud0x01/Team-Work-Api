
"""add task relations and update task structure

Revision ID: add_task_relations
Revises: previous_revision
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'add_task_relations'
down_revision = 'previous_revision'  # Update this with your previous revision
branch_labels = None
depends_on = None


def upgrade():
    # Create task_relationships table
    op.create_table(
        'task_relationships',
        sa.Column('source_task_id', sa.Integer(), nullable=False),
        sa.Column('target_task_id', sa.Integer(), nullable=False),
        sa.Column('relation_type', sa.Enum('PARENT_CHILD', 'BLOCKING', 'RELATED', name='taskrelationtype'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['source_task_id'], ['tasks.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['target_task_id'], ['tasks.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('source_task_id', 'target_task_id', 'relation_type')
    )
    
    # Update tasks table - add status column if not exists
    op.execute("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'taskstatus') THEN
                CREATE TYPE taskstatus AS ENUM ('new', 'todo', 'in_progress', 'review', 'done');
            END IF;
        END $$;
    """)
    
    # Update tasks table - add priority column if not exists
    op.execute("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'taskpriority') THEN
                CREATE TYPE taskpriority AS ENUM ('low', 'medium', 'high', 'urgent');
            END IF;
        END $$;
    """)
    
    # Add columns to tasks table if they don't exist
    op.execute("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                          WHERE table_name='tasks' AND column_name='status') THEN
                ALTER TABLE tasks ADD COLUMN status taskstatus DEFAULT 'new' NOT NULL;
            END IF;
            
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                          WHERE table_name='tasks' AND column_name='priority') THEN
                ALTER TABLE tasks ADD COLUMN priority taskpriority DEFAULT 'medium' NOT NULL;
            END IF;
        END $$;
    """)
    
    # Update task_attachments table to support both files and links
    op.execute("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                          WHERE table_name='task_attachments' AND column_name='file_url') THEN
                ALTER TABLE task_attachments ADD COLUMN file_url VARCHAR;
            END IF;
            
            IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                          WHERE table_name='task_attachments' AND column_name='file_type') THEN
                ALTER TABLE task_attachments ADD COLUMN file_type VARCHAR;
            END IF;
            
            -- Make file_path nullable to support links
            ALTER TABLE task_attachments ALTER COLUMN file_path DROP NOT NULL;
        END $$;
    """)


def downgrade():
    # Drop task_relationships table
    op.drop_table('task_relationships')
    
    # Remove added columns from task_attachments
    op.execute("""
        DO $$ 
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.columns 
                      WHERE table_name='task_attachments' AND column_name='file_url') THEN
                ALTER TABLE task_attachments DROP COLUMN file_url;
            END IF;
            
            IF EXISTS (SELECT 1 FROM information_schema.columns 
                      WHERE table_name='task_attachments' AND column_name='file_type') THEN
                ALTER TABLE task_attachments DROP COLUMN file_type;
            END IF;
        END $$;
    """)
    
    # Drop enum types
    op.execute("DROP TYPE IF EXISTS taskrelationtype;")
