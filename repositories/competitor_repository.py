"""
Competitor Repository

Provides CRUD operations for competitor data with database persistence.
Handles the transition from config.py hardcoded competitors to database storage.
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func

from database.models import Competitor
from database.connection import get_db_session

class CompetitorRepository:
    """Repository for competitor database operations"""
    
    def __init__(self, db_session: Session = None):
        """
        Initialize repository
        
        Args:
            db_session: Optional database session. If not provided, creates new session.
        """
        self.db = db_session or get_db_session()
        self._owns_session = db_session is None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._owns_session and self.db:
            self.db.close()
    
    def get_all(self, active_only: bool = False) -> List[Competitor]:
        """
        Get all competitors
        
        Args:
            active_only: If True, only return active competitors
            
        Returns:
            List of Competitor models
        """
        query = self.db.query(Competitor)
        if active_only:
            query = query.filter(Competitor.active == True)
        return query.order_by(Competitor.name).all()
    
    def get_by_id(self, competitor_id: int) -> Optional[Competitor]:
        """
        Get competitor by ID
        
        Args:
            competitor_id: Database ID of competitor
            
        Returns:
            Competitor model or None if not found
        """
        return self.db.query(Competitor).filter(Competitor.id == competitor_id).first()
    
    def get_by_page_id(self, page_id: str) -> Optional[Competitor]:
        """
        Get competitor by Facebook page ID
        
        Args:
            page_id: Facebook page ID
            
        Returns:
            Competitor model or None if not found
        """
        return self.db.query(Competitor).filter(Competitor.page_id == page_id).first()
    
    def create(self, competitor_data: Dict[str, Any]) -> Competitor:
        """
        Create new competitor
        
        Args:
            competitor_data: Dictionary with competitor fields
            
        Returns:
            Created Competitor model
            
        Raises:
            IntegrityError: If competitor with same page_id already exists
            ValueError: If required fields are missing
        """
        # Validate required fields
        required_fields = ['name', 'page_id']
        for field in required_fields:
            if not competitor_data.get(field):
                raise ValueError(f"Required field '{field}' is missing or empty")
        
        # Check if competitor already exists
        existing = self.get_by_page_id(competitor_data['page_id'])
        if existing:
            raise IntegrityError(
                f"Competitor with page_id '{competitor_data['page_id']}' already exists",
                None, None
            )
        
        # Create competitor
        competitor = Competitor(
            name=competitor_data['name'],
            page_id=competitor_data['page_id'],
            facebook_url=competitor_data.get('facebook_url'),
            category=competitor_data.get('category', 'Unknown'),
            priority=competitor_data.get('priority', 'medium'),
            active=competitor_data.get('active', True)
        )
        
        self.db.add(competitor)
        self.db.commit()
        self.db.refresh(competitor)
        
        return competitor
    
    def update(self, competitor_id: int, update_data: Dict[str, Any]) -> Optional[Competitor]:
        """
        Update existing competitor
        
        Args:
            competitor_id: Database ID of competitor
            update_data: Dictionary with fields to update
            
        Returns:
            Updated Competitor model or None if not found
        """
        competitor = self.get_by_id(competitor_id)
        if not competitor:
            return None
        
        # Update allowed fields
        allowed_fields = ['name', 'facebook_url', 'category', 'priority', 'active']
        for field in allowed_fields:
            if field in update_data:
                setattr(competitor, field, update_data[field])
        
        self.db.commit()
        self.db.refresh(competitor)
        
        return competitor
    
    def update_by_page_id(self, page_id: str, update_data: Dict[str, Any]) -> Optional[Competitor]:
        """
        Update competitor by page_id
        
        Args:
            page_id: Facebook page ID
            update_data: Dictionary with fields to update
            
        Returns:
            Updated Competitor model or None if not found
        """
        competitor = self.get_by_page_id(page_id)
        if not competitor:
            return None
        
        return self.update(competitor.id, update_data)
    
    def delete(self, competitor_id: int) -> bool:
        """
        Delete competitor by ID
        
        Args:
            competitor_id: Database ID of competitor
            
        Returns:
            True if deleted, False if not found
        """
        competitor = self.get_by_id(competitor_id)
        if not competitor:
            return False
        
        self.db.delete(competitor)
        self.db.commit()
        return True
    
    def delete_by_page_id(self, page_id: str) -> bool:
        """
        Delete competitor by page_id
        
        Args:
            page_id: Facebook page ID
            
        Returns:
            True if deleted, False if not found
        """
        competitor = self.get_by_page_id(page_id)
        if not competitor:
            return False
        
        self.db.delete(competitor)
        self.db.commit()
        return True
    
    def get_by_category(self, category: str, active_only: bool = True) -> List[Competitor]:
        """
        Get competitors by category
        
        Args:
            category: Category name
            active_only: If True, only return active competitors
            
        Returns:
            List of Competitor models
        """
        query = self.db.query(Competitor).filter(Competitor.category == category)
        if active_only:
            query = query.filter(Competitor.active == True)
        return query.order_by(Competitor.name).all()
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get competitor statistics
        
        Returns:
            Dictionary with competitor stats
        """
        total = self.db.query(Competitor).count()
        active = self.db.query(Competitor).filter(Competitor.active == True).count()
        
        # Category breakdown
        categories = self.db.query(Competitor.category, func.count(Competitor.id))\
            .group_by(Competitor.category)\
            .all()
        
        # Priority breakdown
        priorities = self.db.query(Competitor.priority, func.count(Competitor.id))\
            .group_by(Competitor.priority)\
            .all()
        
        return {
            'total_competitors': total,
            'active_competitors': active,
            'inactive_competitors': total - active,
            'categories': dict(categories),
            'priorities': dict(priorities)
        }
    
    def bulk_update_status(self, competitor_ids: List[int], active: bool) -> int:
        """
        Bulk update competitor active status
        
        Args:
            competitor_ids: List of competitor IDs to update
            active: New active status
            
        Returns:
            Number of competitors updated
        """
        updated_count = self.db.query(Competitor)\
            .filter(Competitor.id.in_(competitor_ids))\
            .update({'active': active}, synchronize_session=False)
        
        self.db.commit()
        return updated_count

# Convenience functions for one-off operations
def get_all_competitors(active_only: bool = False) -> List[Competitor]:
    """Get all competitors (convenience function)"""
    with CompetitorRepository() as repo:
        return repo.get_all(active_only=active_only)

def get_competitor_by_page_id(page_id: str) -> Optional[Competitor]:
    """Get competitor by page_id (convenience function)"""
    with CompetitorRepository() as repo:
        return repo.get_by_page_id(page_id)

def create_competitor(competitor_data: Dict[str, Any]) -> Competitor:
    """Create new competitor (convenience function)"""
    with CompetitorRepository() as repo:
        return repo.create(competitor_data)