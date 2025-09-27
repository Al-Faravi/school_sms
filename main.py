# main.py

from fastapi import FastAPI, HTTPException, Depends, status
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, DateTime, UniqueConstraint, or_
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import List, Optional
import json
from dotenv import load_dotenv
import os

# ---------------- Database Setup ----------------
load_dotenv()  # Load .env file
DATABASE_URL = os.getenv("DATABASE_URL")  # PostgreSQL URL

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------------- Models ----------------
class Person(Base):
    __tablename__ = "persons"
    id = Column(Integer, primary_key=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    phone = Column(String, nullable=True)
    person_type = Column(String, nullable=False)

    __mapper_args__ = {
        "polymorphic_identity": "person",
        "polymorphic_on": person_type,
        "with_polymorphic": "*"
    }

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def get_role(self):
        raise NotImplementedError

    def get_permissions(self):
        raise NotImplementedError

class Student(Person):
    __tablename__ = "students"
    id = Column(Integer, ForeignKey("persons.id"), primary_key=True)
    student_id = Column(String, unique=True)
    grade_level = Column(String)
    enrollments = relationship("Enrollment", back_populates="student")
    __mapper_args__ = {"polymorphic_identity": "student"}

    def get_role(self):
        return "Student"
    
    def get_permissions(self):
        return ["view_courses", "enroll_course"]

class Teacher(Person):
    __tablename__ = "teachers"
    id = Column(Integer, ForeignKey("persons.id"), primary_key=True)
    employee_id = Column(String, unique=True)
    department = Column(String)
    courses = relationship("Course", back_populates="teacher")
    __mapper_args__ = {"polymorphic_identity": "teacher"}

    def get_role(self):
        return "Teacher"

    def get_permissions(self):
        return ["create_course", "manage_course"]

class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True)
    course_code = Column(String, unique=True)
    title = Column(String)
    capacity = Column(Integer, default=30)
    teacher_id = Column(Integer, ForeignKey("teachers.id"))
    teacher = relationship("Teacher", back_populates="courses")
    enrollments = relationship("Enrollment", back_populates="course")

    @property
    def enrolled_count(self):
        return len([e for e in self.enrollments if e.status=="enrolled"])

    def is_full(self):
        return self.enrolled_count >= self.capacity

class Enrollment(Base):
    __tablename__ = "enrollments"
    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey("students.id"))
    course_id = Column(Integer, ForeignKey("courses.id"))
    status = Column(String, default="enrolled")
    enrollment_date = Column(DateTime, default=datetime.utcnow)

    student = relationship("Student", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")
    __table_args__ = (UniqueConstraint('student_id','course_id',name='unique_student_course'),)

class ScrapedResource(Base):
    __tablename__ = "scraped_resources"
    id = Column(Integer, primary_key=True)
    title = Column(String)
    url = Column(String)
    category = Column(String)
    price = Column(String)
    author = Column(String)
    source_website = Column(String)
    scraped_at = Column(DateTime, default=datetime.utcnow)

# ---------------- Schemas ----------------
class StudentCreate(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    student_id: str
    grade_level: str
    phone: Optional[str]

class TeacherCreate(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    employee_id: str
    department: str
    phone: Optional[str]

class CourseCreate(BaseModel):
    course_code: str
    title: str
    capacity: int
    teacher_id: int

class EnrollmentCreate(BaseModel):
    course_id: int

class ScrapedResourceCreate(BaseModel):
    title: str
    url: str
    category: Optional[str]
    price: Optional[str]
    author: Optional[str]
    source_website: str

# ---------------- FastAPI ----------------
app = FastAPI(title="School Management System", version="1.0")
Base.metadata.create_all(bind=engine)

@app.get("/")
def root():
    return {"message": "School Management System API", "endpoints": ["/students","/teachers","/courses","/scraped_resources"]}

# -------- Student CRUD --------
@app.post("/students", status_code=status.HTTP_201_CREATED)
def create_student(data: StudentCreate, db: Session = Depends(get_db)):
    if db.query(Student).filter(or_(Student.email==data.email, Student.student_id==data.student_id)).first():
        raise HTTPException(400, "Student email or ID already exists")
    student = Student(**data.dict(), person_type="student")
    db.add(student)
    db.commit()
    db.refresh(student)
    return {"id": student.id, "full_name": student.full_name, "student_id": student.student_id}

@app.get("/students", response_model=List[StudentCreate])
def list_students(db: Session = Depends(get_db)):
    return db.query(Student).all()

@app.get("/students/{student_id}")
def get_student(student_id:int, db: Session=Depends(get_db)):
    student = db.query(Student).filter(Student.id==student_id).first()
    if not student: raise HTTPException(404,"Student not found")
    return {"id": student.id, "full_name": student.full_name, "student_id": student.student_id}

@app.put("/students/{student_id}")
def update_student(student_id:int, data: StudentCreate, db: Session=Depends(get_db)):
    student = db.query(Student).filter(Student.id==student_id).first()
    if not student: raise HTTPException(404,"Student not found")
    for key, value in data.dict().items(): setattr(student,key,value)
    db.commit(); db.refresh(student)
    return {"id": student.id, "full_name": student.full_name, "student_id": student.student_id}

@app.delete("/students/{student_id}")
def delete_student(student_id:int, db: Session=Depends(get_db)):
    student = db.query(Student).filter(Student.id==student_id).first()
    if not student: raise HTTPException(404,"Student not found")
    db.delete(student); db.commit()
    return {"message":"Deleted successfully"}

# -------- Teacher CRUD --------
@app.post("/teachers", status_code=status.HTTP_201_CREATED)
def create_teacher(data: TeacherCreate, db: Session = Depends(get_db)):
    if db.query(Teacher).filter(or_(Teacher.email==data.email, Teacher.employee_id==data.employee_id)).first():
        raise HTTPException(400, "Teacher email or employee ID already exists")
    teacher = Teacher(**data.dict(), person_type="teacher")
    db.add(teacher); db.commit(); db.refresh(teacher)
    return {"id": teacher.id, "full_name": teacher.full_name, "employee_id": teacher.employee_id}

@app.get("/teachers", response_model=List[TeacherCreate])
def list_teachers(db: Session = Depends(get_db)):
    return db.query(Teacher).all()

@app.put("/teachers/{teacher_id}")
def update_teacher(teacher_id:int, data: TeacherCreate, db: Session=Depends(get_db)):
    teacher = db.query(Teacher).filter(Teacher.id==teacher_id).first()
    if not teacher: raise HTTPException(404,"Teacher not found")
    for key, value in data.dict().items(): setattr(teacher,key,value)
    db.commit(); db.refresh(teacher)
    return {"id": teacher.id, "full_name": teacher.full_name, "employee_id": teacher.employee_id}

@app.delete("/teachers/{teacher_id}")
def delete_teacher(teacher_id:int, db: Session=Depends(get_db)):
    teacher = db.query(Teacher).filter(Teacher.id==teacher_id).first()
    if not teacher: raise HTTPException(404,"Teacher not found")
    db.delete(teacher); db.commit()
    return {"message":"Deleted successfully"}

# -------- Course CRUD --------
@app.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(data:CourseCreate, db:Session=Depends(get_db)):
    course = Course(**data.dict())
    db.add(course); db.commit(); db.refresh(course)
    return {"id":course.id,"title":course.title,"course_code":course.course_code}

@app.get("/courses", response_model=List[CourseCreate])
def list_courses(db:Session=Depends(get_db)):
    return db.query(Course).all()

@app.put("/courses/{course_id}")
def update_course(course_id:int, data:CourseCreate, db:Session=Depends(get_db)):
    course = db.query(Course).filter(Course.id==course_id).first()
    if not course: raise HTTPException(404,"Course not found")
    for key, value in data.dict().items(): setattr(course,key,value)
    db.commit(); db.refresh(course)
    return {"id":course.id,"title":course.title,"course_code":course.course_code}

@app.delete("/courses/{course_id}")
def delete_course(course_id:int, db:Session=Depends(get_db)):
    course = db.query(Course).filter(Course.id==course_id).first()
    if not course: raise HTTPException(404,"Course not found")
    db.delete(course); db.commit()
    return {"message":"Deleted successfully"}

# -------- Enrollment --------
@app.post("/students/{student_id}/enroll")
def enroll_student(student_id:int, data:EnrollmentCreate, db:Session=Depends(get_db)):
    student = db.query(Student).filter(Student.id==student_id).first()
    course = db.query(Course).filter(Course.id==data.course_id).first()
    if not student or not course: raise HTTPException(404,"Student or Course not found")
    if course.is_full(): raise HTTPException(400,"Course is full")
    existing = db.query(Enrollment).filter(Enrollment.student_id==student_id, Enrollment.course_id==data.course_id).first()
    if existing: raise HTTPException(400,"Already enrolled")
    enrollment = Enrollment(student_id=student_id, course_id=data.course_id)
    db.add(enrollment); db.commit(); db.refresh(enrollment)
    return {"enrollment_id": enrollment.id, "student_id": student_id, "course_id": data.course_id}

@app.get("/enrollments")
def list_enrollments(db:Session=Depends(get_db)):
    return db.query(Enrollment).all()

@app.delete("/enrollments/{enrollment_id}")
def delete_enrollment(enrollment_id:int, db:Session=Depends(get_db)):
    enrollment = db.query(Enrollment).filter(Enrollment.id==enrollment_id).first()
    if not enrollment: raise HTTPException(404,"Enrollment not found")
    db.delete(enrollment); db.commit()
    return {"message":"Deleted successfully"}

# -------- Scraped Data --------
@app.post("/import/scraped")
def import_scraped(db:Session=Depends(get_db)):
    try:
        with open("scraped.json","r",encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            res = ScrapedResource(**item)
            db.add(res)
        db.commit()
        return {"message": f"Imported {len(data)} resources"}
    except Exception as e:
        raise HTTPException(400,str(e))

@app.get("/scraped_resources")
def list_scraped(db:Session=Depends(get_db)):
    return db.query(ScrapedResource).all()



class OOPPerson(BaseModel):
    id: int
    name: str
    role: str

@app.get("/demo/oop", response_model=List[OOPPerson])
def oop_demo(db: Session = Depends(get_db)):
    people = db.query(Person).all()
    return [
        {"id": p.id, "name": p.full_name, "role": p.get_role() if hasattr(p, "get_role") else "Person"} 
        for p in people
    ]

# -------- Run Server --------
if __name__=="__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
