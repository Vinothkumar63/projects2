
import threading
import time
from solution.models import AutomationControl
from solution.services.email_processor import EmailProcessor
import logging

logger = logging.getLogger(__name__)

class AutomationService:
    _thread = None
    _stop_event = threading.Event()
    
    @classmethod
    def start(cls):
        """
        Start the automation loop if not already running.
        Also sets the DB flag to True.
        """
        # Set DB flag
        control, _ = AutomationControl.objects.get_or_create(pk=1)
        control.is_active = True
        control.save()
        
        # Start thread if not alive
        if cls._thread is None or not cls._thread.is_alive():
            cls._stop_event.clear()
            cls._thread = threading.Thread(target=cls._run_loop, daemon=True)
            cls._thread.start()
            
    @classmethod
    def stop(cls):
        """
        Stop the automation loop.
        Sets DB flag to False.
        """
        control, _ = AutomationControl.objects.get_or_create(pk=1)
        control.is_active = False
        control.save()
        
        cls._stop_event.set()
        
    @classmethod
    def status(cls):
        """
        Return status dict: {'active': bool, 'status_text': str}
        """
        control, _ = AutomationControl.objects.get_or_create(pk=1)
        is_running = cls._thread is not None and cls._thread.is_alive()
        
        # Sync: if DB says active but thread died, it's 'Error/Restarting'
        # For simplicity, we just return the DB status mostly, 
        # but the UI might want to know if the thread is actually hot.
        
        return {
            'active': control.is_active,
            'thread_active': is_running
        }

    @classmethod
    def _run_loop(cls):
        """
        The actual loop running in the background thread.
        """
        logger.info("Automation Service: Started")
        
        processor = EmailProcessor()
        
        while not cls._stop_event.is_set():
            # Double check DB flag in case it was changed externally
            try:
                # We need to close db connections in thread 
                # django handles this automatically in views, but in threads we must be careful
                # However, for simple use:
                from django.db import connection
                connection.close() # Ensure we get fresh data
                
                control = AutomationControl.objects.first()
                if not control or not control.is_active:
                    logger.info("Automation Service: DB Flag is OFF. Stopping.")
                    break
                
                # RUN TASK
                logger.info("Automation Service: Checking emails...")
                processor.process_emails()
                
            except Exception as e:
                logger.error(f"Automation Service Error: {e}")
            
            # Sleep for X seconds (e.g. 60s)
            # Use wait to allow interrupt
            if cls._stop_event.wait(timeout=60):
                break
        
        logger.info("Automation Service: Stopped")
