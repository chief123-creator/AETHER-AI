"""
Task scheduler for reminders and delayed tasks.
Runs in background, checking every second.
"""

import asyncio
import threading
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime, timedelta
import uuid

from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ScheduledTask:
    """A task scheduled for future execution."""
    id: str
    name: str
    execute_at: datetime
    callback: Callable
    args: tuple
    kwargs: Dict[str, Any]
    recurring: bool = False
    interval_seconds: Optional[int] = None
    executed: bool = False


class Scheduler:
    """
    Background scheduler for reminders and delayed tasks.
    
    Features:
    - One-time reminders
    - Recurring tasks
    - Precise timing
    - Runs in separate thread with independent event loop
    """
    
    def __init__(self):
        self._tasks: List[ScheduledTask] = []
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        
        # Callbacks
        self.on_reminder: Optional[Callable] = None
        
        logger.info("Scheduler ready")
    
    def start(self):
        """Start the scheduler loop in a separate thread."""
        if not self._running:
            self._running = True
            self._thread = threading.Thread(target=self._run_in_thread, daemon=True)
            self._thread.start()
            logger.info("Scheduler started")
    
    def stop(self):
        """Stop the scheduler."""
        self._running = False
        if self._loop and not self._loop.is_closed():
            # Cancel all pending tasks in the scheduler's loop
            pending = asyncio.all_tasks(self._loop)
            for task in pending:
                task.cancel()
        logger.info("Scheduler stopped")
    
    def _run_in_thread(self):
        """Run the scheduler loop in its own thread with its own event loop."""
        try:
            # Create a new event loop for this thread
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            
            # Run the async loop
            self._loop.run_until_complete(self._loop_async())
        except Exception as e:
            logger.error(f"Scheduler thread error: {e}")
        finally:
            if self._loop and not self._loop.is_closed():
                self._loop.close()
            logger.info("Scheduler thread stopped")
    
    async def _loop_async(self):
        """Main scheduler loop."""
        while self._running:
            now = datetime.now()
            
            for task in self._tasks[:]:
                if not task.executed and now >= task.execute_at:
                    # Execute the task
                    try:
                        if asyncio.iscoroutinefunction(task.callback):
                            await task.callback(*task.args, **task.kwargs)
                        else:
                            task.callback(*task.args, **task.kwargs)
                        
                        task.executed = True
                        logger.info(f"Scheduled task executed: {task.name}")
                        
                        # Handle recurring tasks
                        if task.recurring and task.interval_seconds:
                            new_task = ScheduledTask(
                                id=str(uuid.uuid4())[:8],
                                name=task.name,
                                execute_at=now + timedelta(seconds=task.interval_seconds),
                                callback=task.callback,
                                args=task.args,
                                kwargs=task.kwargs,
                                recurring=True,
                                interval_seconds=task.interval_seconds
                            )
                            self._tasks.append(new_task)
                        
                        if self.on_reminder:
                            self.on_reminder(task)
                            
                    except Exception as e:
                        logger.error(f"Scheduled task failed: {task.name}: {e}")
                
                # Remove executed one-time tasks
                if task.executed and not task.recurring:
                    self._tasks.remove(task)
            
            await asyncio.sleep(1)  # Check every second
    
    def schedule_reminder(
        self,
        message: str,
        delay_seconds: float,
        callback: Optional[Callable] = None
    ) -> str:
        """
        Schedule a reminder.
        
        Args:
            message: Reminder message
            delay_seconds: Delay in seconds
            callback: Function to call when reminder fires
            
        Returns:
            Task ID
        """
        task_id = str(uuid.uuid4())[:8]
        
        task = ScheduledTask(
            id=task_id,
            name=f"Reminder: {message[:50]}",
            execute_at=datetime.now() + timedelta(seconds=delay_seconds),
            callback=callback or self._default_reminder,
            args=(message,),
            kwargs={}
        )
        
        self._tasks.append(task)
        logger.info(f"Reminder scheduled: [{task_id}] in {delay_seconds}s: {message}")
        
        return task_id
    
    async def _default_reminder(self, message: str):
        """Default reminder callback."""
        logger.info(f"🔔 REMINDER: {message}")
    
    def schedule_recurring(
        self,
        name: str,
        interval_seconds: int,
        callback: Callable,
        *args,
        **kwargs
    ) -> str:
        """Schedule a recurring task."""
        task_id = str(uuid.uuid4())[:8]
        
        task = ScheduledTask(
            id=task_id,
            name=name,
            execute_at=datetime.now() + timedelta(seconds=interval_seconds),
            callback=callback,
            args=args,
            kwargs=kwargs,
            recurring=True,
            interval_seconds=interval_seconds
        )
        
        self._tasks.append(task)
        logger.info(f"Recurring task scheduled: [{task_id}] every {interval_seconds}s: {name}")
        
        return task_id
    
    def cancel(self, task_id: str) -> bool:
        """Cancel a scheduled task."""
        for task in self._tasks:
            if task.id == task_id:
                self._tasks.remove(task)
                logger.info(f"Scheduled task cancelled: [{task_id}]")
                return True
        return False
    
    def get_pending(self) -> List[Dict]:
        """Get pending tasks."""
        now = datetime.now()
        return [
            {
                'id': t.id,
                'name': t.name,
                'execute_at': str(t.execute_at),
                'seconds_remaining': (t.execute_at - now).total_seconds(),
                'recurring': t.recurring
            }
            for t in self._tasks if not t.executed
        ]


__all__ = ["Scheduler", "ScheduledTask"]