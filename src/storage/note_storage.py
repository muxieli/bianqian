"""
存储模块 - 便签数据持久化管理

遵循单一职责原则，封装数据存储操作
"""
import json
import os
import logging
from datetime import datetime
from typing import Dict, List, Optional

from src.config.settings import DATA_PATH, STATUS_MARKERS
from src.utils.helpers import clean_data, atomic_write_json

logger = logging.getLogger(__name__)


class NoteStorage:
    """
    便签数据存储管理器
    
    提供便签数据的持久化操作，包括保存、加载、验证等功能
    """
    
    def __init__(self, db_path: str = None):
        self._db_path = db_path or str(DATA_PATH)
        self._init_db()
    
    def _init_db(self) -> None:
        """初始化数据库文件"""
        try:
            db_dir = os.path.dirname(self._db_path)
            os.makedirs(db_dir, exist_ok=True)
            
            if not os.path.exists(self._db_path):
                self._write_data([])
            else:
                self._validate_db()
        except Exception as e:
            logger.error(f"初始化数据库失败: {e}")
    
    def _validate_db(self) -> None:
        """验证数据库文件有效性"""
        try:
            with open(self._db_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    data = json.loads(content)
                    if not isinstance(data, list):
                        raise ValueError("数据格式无效")
        except (json.JSONDecodeError, ValueError) as e:
            backup_path = self._db_path + '.bak'
            if os.path.exists(self._db_path):
                os.replace(self._db_path, backup_path)
            self._write_data([])
            logger.warning(f"数据文件已损坏，已备份到 {backup_path}")
    
    def _write_data(self, data: List[Dict]) -> bool:
        """
        写入数据到数据库
        
        Args:
            data: 要写入的数据
            
        Returns:
            bool: 是否写入成功
        """
        return atomic_write_json(self._db_path, data)
    
    def _read_data(self) -> List[Dict]:
        """
        读取数据库中的数据
        
        Returns:
            List[Dict]: 便签数据列表
        """
        try:
            if not os.path.exists(self._db_path):
                return []
            
            with open(self._db_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    return []
                data = json.loads(content)
                if not isinstance(data, list):
                    return []
                return data
        except Exception as e:
            logger.error(f"读取数据库失败: {e}")
            return []
    
    def save_note(self, note_data: Dict, batch_mode: bool = False) -> bool:
        """
        保存便签数据
        
        Args:
            note_data: 便签数据字典
            batch_mode: 是否为批量保存模式
            
        Returns:
            bool: 是否保存成功
        """
        try:
            notes_data = self._read_data()
            
            note_data['last_modified'] = datetime.now().isoformat()
            
            if 'id' not in note_data:
                note_data['id'] = len(notes_data) + 1
            
            note_index = next(
                (i for i, n in enumerate(notes_data) if n.get('id') == note_data['id']),
                -1
            )
            
            if note_index != -1:
                notes_data[note_index] = note_data
            else:
                notes_data.append(note_data)
            
            # 清除所有已删除标记的条目
            notes_data = [n for n in notes_data if not n.get('is_deleted', False)]
            
            cleaned_data = clean_data(notes_data)
            
            if self._write_data(cleaned_data):
                if not batch_mode:
                    logger.debug(f"便签 {note_data['id']} 保存成功")
                return True
            return False
        except Exception as e:
            if not batch_mode:
                logger.error(f"保存便签失败: {e}")
            return False
    
    def load_notes(self) -> List[Dict]:
        """
        加载所有便签数据
        
        Returns:
            List[Dict]: 有效的便签数据列表
        """
        try:
            notes_data = self._read_data()
            return [
                note for note in notes_data
                if isinstance(note, dict) and
                all(k in note for k in ['id', 'x', 'y', 'content']) and
                note.get('id') is not None and
                not note.get('is_deleted', False)
            ]
        except Exception as e:
            logger.error(f"加载便签失败: {e}")
            return []
    
    def delete_note(self, note_id: int) -> bool:
        """
        删除便签（从文件中彻底删除）
        
        Args:
            note_id: 便签ID
            
        Returns:
            bool: 是否操作成功
        """
        try:
            notes_data = self._read_data()
            
            note_index = next(
                (i for i, n in enumerate(notes_data) if n.get('id') == note_id),
                -1
            )
            
            if note_index != -1:
                del notes_data[note_index]
                return self._write_data(notes_data)
            
            return False
        except Exception as e:
            logger.error(f"删除便签失败: {e}")
            return False
    
    def get_note_count(self) -> int:
        """
        获取便签数量
        
        Returns:
            int: 有效便签数量
        """
        return len(self.load_notes())