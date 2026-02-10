from solution.models import JobRouter

def detect_job(body):
    body = body.lower()
    for job in JobRouter.objects.all():
        if job.code_word.lower() in body:
            return job
    return None
