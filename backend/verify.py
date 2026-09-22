import sys
import traceback

try:
    from django.contrib.auth import get_user_model
    from apps.skills.models import Skill
    from apps.resumes.models import Resume, ResumeSkill
    from apps.jobs.models import JobDescription, JobSkill
    from apps.matching.models import MatchAnalysis
    from apps.interviews.models import InterviewSession, InterviewTurn
    from django.db import models

    User = get_user_model()
    
    # A. User -> UUID PK
    assert isinstance(User._meta.pk, models.UUIDField), 'User PK is not UUIDField'
    
    def check_common(model):
        assert isinstance(model._meta.get_field('id'), models.UUIDField), f'{model.__name__} PK is not UUID'
        assert isinstance(model._meta.get_field('created_at'), models.DateTimeField), f'{model.__name__} created_at missing'
        assert isinstance(model._meta.get_field('updated_at'), models.DateTimeField), f'{model.__name__} updated_at missing'
        # Soft delete fields
        assert isinstance(model._meta.get_field('is_deleted'), models.BooleanField), f'{model.__name__} is_deleted missing'
        assert isinstance(model._meta.get_field('deleted_at'), models.DateTimeField), f'{model.__name__} deleted_at missing'
    
    for m in [Skill, Resume, ResumeSkill, JobDescription, JobSkill, MatchAnalysis, InterviewSession, InterviewTurn]:
        check_common(m)
        
    # B. Resume -> User
    assert Resume._meta.get_field('user').remote_field.model == User, 'Resume missing User FK'
    # C. Resume -> Skill through ResumeSkill
    assert ResumeSkill._meta.get_field('resume').remote_field.model == Resume, 'ResumeSkill missing Resume FK'
    assert ResumeSkill._meta.get_field('skill').remote_field.model == Skill, 'ResumeSkill missing Skill FK'
    
    # D. JobDescription -> User
    assert JobDescription._meta.get_field('user').remote_field.model == User, 'JobDescription missing User FK'
    # E. JobDescription -> Skill through JobSkill
    assert JobSkill._meta.get_field('job_description').remote_field.model == JobDescription, 'JobSkill missing JobDescription FK'
    assert JobSkill._meta.get_field('skill').remote_field.model == Skill, 'JobSkill missing Skill FK'
    
    # F. MatchAnalysis -> User + Resume + JobDescription
    assert MatchAnalysis._meta.get_field('user').remote_field.model == User, 'MatchAnalysis missing User FK'
    assert MatchAnalysis._meta.get_field('resume').remote_field.model == Resume, 'MatchAnalysis missing Resume FK'
    assert MatchAnalysis._meta.get_field('job_description').remote_field.model == JobDescription, 'MatchAnalysis missing JobDescription FK'
    
    # G. InterviewSession -> User + optional Resume + optional JobDescription
    assert InterviewSession._meta.get_field('user').remote_field.model == User, 'InterviewSession missing User FK'
    assert InterviewSession._meta.get_field('resume').remote_field.model == Resume, 'InterviewSession missing Resume FK'
    assert InterviewSession._meta.get_field('resume').null == True, 'InterviewSession Resume FK not nullable'
    assert InterviewSession._meta.get_field('job_description').remote_field.model == JobDescription, 'InterviewSession missing JobDescription FK'
    assert InterviewSession._meta.get_field('job_description').null == True, 'InterviewSession JobDescription FK not nullable'
    
    # H. InterviewTurn -> InterviewSession
    assert InterviewTurn._meta.get_field('session').remote_field.model == InterviewSession, 'InterviewTurn missing InterviewSession FK'
    
    # J. Skill hierarchy parent FK
    assert Skill._meta.get_field('parent').remote_field.model == Skill, 'Skill parent not self referencing'
    assert Skill._meta.get_field('parent').null == True, 'Skill parent not nullable'
    
    # K. Embedding configuration
    from ai.embeddings.config import EMBEDDING_MODEL_NAME, EMBEDDING_DIMENSION
    assert EMBEDDING_MODEL_NAME == 'sentence-transformers/all-MiniLM-L6-v2', 'Wrong embedding model'
    assert EMBEDDING_DIMENSION == 384, 'Wrong dimension in config'
    
    assert Skill._meta.get_field('embedding').dimensions == 384, 'Skill embedding dimension wrong'
    assert Resume._meta.get_field('embedding').dimensions == 384, 'Resume embedding dimension wrong'
    assert JobDescription._meta.get_field('embedding').dimensions == 384, 'JobDescription embedding dimension wrong'
    
    print('ALL CHECKS PASSED SUCCESSFULLY.')
except Exception as e:
    traceback.print_exc()
    sys.exit(1)
