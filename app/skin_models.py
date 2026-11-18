"""Customer skin analyses: AI result per photo, stored only with the customer's explicit consent."""
from .time_utils import vn_now
from datetime import datetime
from .extensions import db


class SkinAnalysis(db.Model):
    __tablename__ = 'skin_analysis'
    id = db.Column(db.Integer, primary_key=True)
    makh = db.Column(db.Integer, db.ForeignKey('khachhang.makh'), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False)  # ok | location_only | demo (retake_photo is never stored)
    lesion_count = db.Column(db.Integer, nullable=False, default=0)
    confident_count = db.Column(db.Integer, nullable=False, default=0)
    type_counts = db.Column(db.JSON, nullable=False)  # lesions per shown type (every lesion in demo)
    result = db.Column(db.JSON, nullable=False)  # AI response (boxes, types, checks, zones)
    image_file = db.Column(db.String(80))  # uploads/skin/<makh>/<file>; private
    image_width = db.Column(db.Integer)
    image_height = db.Column(db.Integer)
    consent_version = db.Column(db.String(20), nullable=False)
    consent_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=vn_now)
