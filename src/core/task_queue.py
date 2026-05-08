"""
Task queue for background operations.
Allows Aether to handle multiple tasks asynchronously.
"""

import asyncio
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import uuid

from src.utils.logger import get_logger

logger = get_logger(__name__)


class TaskPriority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    """A single task in the queue."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    callback: Optional[Callable] = None
    args: tuple = field(default_factory=tuple)
    kwargs: Dict[str, Any] = field(default_factory=dict)
    result: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    timeout: Optional[float] = None  # Timeout in seconds
    
    @property
    def duration(self) -> Optional[float]:
        """Task duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'priority': self.priority.name,
            'status': self.status.value,
            'created_at': str(self.created_at),
            'duration': self.duration
        }


class TaskQueue:
    """
    Async task queue for background operations.
    
    Features:
    - Priority-based execution
    - Task timeout support
    - Progress tracking
    - Concurrent task limiting
    """
    
    def __init__(self, max_concurrent: int = 3):
        self._queue: List[Task] = []
        self._running: Dict[str, asyncio.Task] = {}
        self._completed: List[Task] = []
        self._max_concurrent = max_concurrent
        self._processing = False
        
        # Callbacks
        self.on_task_start: Optional[Callable] = None
        self.on_task_complete: Optional[Callable] = None
        self.on_task_fail: Optional[Callable] = None
        
        logger.info(f"TaskQueue ready (max concurrent: {max_concurrent})")
    
    def add_task(
        self,
        name: str,
        callback: Callable,
        *args,
        description: str = "",
        priority: TaskPriority = TaskPriority.NORMAL,
        timeout: Optional[float] = None,
        **kwargs
    ) -> str:
        """
        Add a task to the queue.
        
        Args:
            name: Task name
            callback: Async function to execute
            *args: Positional arguments for callback
            description: Human-readable description
            priority: Task priority
            timeout: Timeout in seconds
            **kwargs: Keyword arguments for callback
            
        Returns:
            Task ID
        """
        task = Task(
            name=name,
            description=description or name,
            priority=priority,
            callback=callback,
            args=args,
            kwargs=kwargs,
            timeout=timeout
        )
        
        self._queue.append(task)
        
        # Sort by priority (highest first)
        self._queue.sort(key=lambda t: t.priority.value, reverse=True)
        
        logger.info(f"Task added: [{task.id}] {name} (priority: {priority.name})")
        
        # Start processing if not already
        if not self._processing:
            asyncio.create_task(self._process_queue())
        
        return task.id
    
    async def _process_queue(self):
        """Process tasks from the queue."""
        self._processing = True
        
        while self._queue or self._running:
            # Process pending tasks
            while len(self._running) < self._max_concurrent and self._queue:
                task = self._queue.pop(0)
                await self._execute_task(task)
            
            # Wait a bit before checking again
            await asyncio.sleep(0.5)
            
            # Stop if queue is empty and nothing running
            if not self._queue and not self._running:
                break
        
        self._processing = False
        logger.debug("Queue processing complete")
    
    async def _execute_task(self, task: Task):
        """Execute a single task."""
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        
        self._running[task.id] = asyncio.current_task()
        
        if self.on_task_start:
            self.on_task_start(task)
        
        logger.debug(f"Task started: [{task.id}] {task.name}")
        
        try:
            if task.timeout:
                result = await asyncio.wait_for(
                    task.callback(*task.args, **task.kwargs),
                    timeout=task.timeout
                )
            else:
                result = await task.callback(*task.args, **task.kwargs)
            
            task.result = result
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            
            logger.info(f"Task completed: [{task.id}] {task.name} ({task.duration:.2f}s)")
            
            if self.on_task_complete:
                self.on_task_complete(task)
                
        except asyncio.TimeoutError:
            task.status = TaskStatus.FAILED
            task.error = f"Timeout after {task.timeout}s"
            task.completed_at = datetime.now()
            logger.warning(f"Task timeout: [{task.id}] {task.name}")
            
            if self.on_task_fail:
                self.on_task_fail(task)
                
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.now()
            logger.error(f"Task failed: [{task.id}] {task.name}: {e}")
            
            if self.on_task_fail:
                self.on_task_fail(task)
        
        finally:
            self._running.pop(task.id, None)
            self._completed.append(task)
            
            # Keep only last 100 completed tasks
            if len(self._completed) > 100:
                self._completed = self._completed[-100:]
    
    def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending or running task."""
        # Check pending queue
        for task in self._queue:
            if task.id == task_id:
                task.status = TaskStatus.CANCELLED
                self._queue.remove(task)
                logger.info(f"Task cancelled: [{task_id}]")
                return True
        
        # Check running tasks
        if task_id in self._running:
            async_task = self._running[task_id]
            async_task.cancel()
            logger.info(f"Task cancellation requested: [{task_id}]")
            return True
        
        return False
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID."""
        all_tasks = self._queue + list(self._running.values()) + self._completed  # Note: _running has asyncio.Tasks, not our Tasks
        for task in self._queue + self._completed:
            if task.id == task_id:
                return task
        return None
    
    def get_status(self) -> Dict[str, Any]:
        """Get queue status."""
        return {
            'pending': len(self._queue),
            'running': len(self._running),
            'completed': len(self._completed),
            'tasks': [t.to_dict() for t in self._queue[:5]],
            'recent': [t.to_dict() for t in self._completed[-5:]]
        }
    
    def clear_completed(self):
        """Clear completed tasks."""
        self._completed.clear()
        logger.info("Completed tasks cleared")
    
    @property
    def is_busy(self) -> bool:
        return len(self._running) > 0 or len(self._queue) > 0
    
    @property
    def pending_count(self) -> int:
        return len(self._queue)
    
    @property
    def running_count(self) -> int:
        return len(self._running)


__all__ = ["TaskQueue", "Task", "TaskPriority", "TaskStatus"]