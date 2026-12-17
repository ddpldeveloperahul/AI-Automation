try:
    import sys
    import pymysql
    import pymysql.converters
    import pymysql.constants.FIELD_TYPE as FIELD_TYPE

    # Install pymysql as MySQLdb and ensure submodules point to pymysql
    pymysql.install_as_MySQLdb()
    sys.modules["MySQLdb.converters"] = pymysql.converters
    sys.modules["MySQLdb.constants"] = pymysql.constants
    sys.modules["MySQLdb.constants.FIELD_TYPE"] = pymysql.constants.FIELD_TYPE

    _orig_convert_datetime = pymysql.converters.convert_datetime
    _orig_convert_date = pymysql.converters.convert_date

    def safe_convert_datetime(obj):
        res = _orig_convert_datetime(obj)
        # Convert WordPress zero/invalid dates like '0000-00-00 00:00:00' to None
        if isinstance(res, str):
            return None
        return res

    def safe_convert_date(obj):
        res = _orig_convert_date(obj)
        # Convert WordPress zero/invalid dates like '0000-00-00' to None
        if isinstance(res, str):
            return None
        return res

    pymysql.converters.convert_datetime = safe_convert_datetime
    pymysql.converters.convert_date = safe_convert_date
    pymysql.converters.conversions[FIELD_TYPE.DATETIME] = safe_convert_datetime
    pymysql.converters.conversions[FIELD_TYPE.TIMESTAMP] = safe_convert_datetime
    pymysql.converters.conversions[FIELD_TYPE.DATE] = safe_convert_date
except Exception:
    pass
